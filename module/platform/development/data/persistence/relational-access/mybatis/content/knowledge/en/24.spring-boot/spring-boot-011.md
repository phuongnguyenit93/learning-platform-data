# Handling Multiple DataSources with Explicit Configuration

When a Spring Boot application uses multiple data sources, a single default MyBatis setup cannot express every access path. You must explicitly define which `DataSource`, `SqlSessionFactory`, `SqlSessionTemplate`, and transaction manager each Mapper group uses.

The goal is to make data source selection visible directly in configuration, rather than letting bean names or an implicit `@Primary` decide critical queries. Proper wiring is especially vital when multiple statements must commit or roll back together in one business unit of work.

## 1. Why Single-DataSource Configuration Is No Longer Enough

In the simple case, the starter can detect one eligible `DataSource` and create a default factory and template. With two sources and no clear default candidate, auto-configuration should not randomly pick one.

Even when one source is marked `@Primary`, the starter still does not automatically create a complete MyBatis suite per source. A user-declared factory bean also causes default factory creation to back off under bean-type conditions.

```text
Single-source app
    DataSource --> factory --> template --> Mappers

Two-source app
    salesDataSource  --> salesFactory  --> salesTemplate  --> Sales Mappers
    reportDataSource --> reportFactory --> reportTemplate --> Report Mappers
```

Do not treat adding a second URL in YAML as having created the second data source stack. Corresponding beans and usage bindings are required.

## 2. Map Resources Before Writing Configuration

Example application with a sales source and a reporting source:

| Component | Sales | Reporting |
|---|---|---|
| `DataSource` | `salesDataSource` | `reportDataSource` |
| `SqlSessionFactory` | `salesSqlSessionFactory` | `reportSqlSessionFactory` |
| `SqlSessionTemplate` | `salesSqlSessionTemplate` | `reportSqlSessionTemplate` |
| Transaction manager | `salesTransactionManager` | `reportTransactionManager` |
| Mapper package | `example.sales.mapper` | `example.report.mapper` |
| Mapper XML | `mapper/sales/` | `mapper/report/` |

Clear naming turns configuration review into checking a relationship table. Mapper packages and XML directories should also be kept separate to avoid loading wrong statements or cross-scanning interfaces.

The two sources may reside on different hosts, different schemas, or even the same database with separate pools. Even with identical URLs, two independent pools do not automatically form a single JDBC transaction resource.

## 3. Declaring Two Connection Pools

Example using HikariCP, assuming the pool library and PostgreSQL JDBC driver are on the classpath. Configuration binds directly to `HikariDataSource`, hence using Hikari's `jdbc-url` property:

```yaml
app:
  datasource:
    sales:
      jdbc-url: jdbc:postgresql://localhost:5432/sales_db
      username: ${SALES_DB_USER}
      password: ${SALES_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 10
    report:
      jdbc-url: jdbc:postgresql://localhost:5432/report_db
      username: ${REPORT_DB_USER}
      password: ${REPORT_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 5
```

Environment variables must be provided at runtime. Property names in the example reflect direct Hikari binding; if using `DataSourceProperties` or another config class, follow that approach's property contract.

```java
package example.config;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DataSourceConfig {

    @Bean("salesDataSource")
    @ConfigurationProperties(prefix = "app.datasource.sales")
    public HikariDataSource salesDataSource() {
        return new HikariDataSource();
    }

    @Bean("reportDataSource")
    @ConfigurationProperties(prefix = "app.datasource.report")
    public HikariDataSource reportDataSource() {
        return new HikariDataSource();
    }
}
```

This configuration does not mark either source `@Primary`; downstream components use explicit qualifiers. If the project genuinely has a default source, `@Primary` can be added by design, while still wiring each MyBatis group explicitly.

Do not mix in an unclear `spring.datasource` block just to get the app to start. First determine which configuration creates each source and who consumes it.

## 4. Creating Factory, Template, and Transaction Manager for Each Source

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.boot.autoconfigure.SpringBootVFS;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class MyBatisConfig {

    @Bean("salesSqlSessionFactory")
    public SqlSessionFactory salesSqlSessionFactory(
            @Qualifier("salesDataSource") DataSource dataSource)
            throws Exception {
        return buildFactory(dataSource, "classpath*:mapper/sales/**/*.xml");
    }

    @Bean("reportSqlSessionFactory")
    public SqlSessionFactory reportSqlSessionFactory(
            @Qualifier("reportDataSource") DataSource dataSource)
            throws Exception {
        return buildFactory(dataSource, "classpath*:mapper/report/**/*.xml");
    }

    @Bean("salesSqlSessionTemplate")
    public SqlSessionTemplate salesSqlSessionTemplate(
            @Qualifier("salesSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("reportSqlSessionTemplate")
    public SqlSessionTemplate reportSqlSessionTemplate(
            @Qualifier("reportSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("salesTransactionManager")
    public PlatformTransactionManager salesTransactionManager(
            @Qualifier("salesDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean("reportTransactionManager")
    public PlatformTransactionManager reportTransactionManager(
            @Qualifier("reportDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    private SqlSessionFactory buildFactory(DataSource dataSource,
                                            String mapperPattern)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setVfs(SpringBootVFS.class);
        factory.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources(mapperPattern));

        org.apache.ibatis.session.Configuration configuration =
                new org.apache.ibatis.session.Configuration();
        configuration.setMapUnderscoreToCamelCase(true);
        factory.setConfiguration(configuration);

        return factory.getObject();
    }
}
```

Each manager receives the exact data source used by its corresponding factory. `SqlSessionFactoryBean` uses Spring-integrated transaction handling by default; do not switch to a standalone JDBC transaction strategy when Spring transactions are intended.

`SpringBootVFS` assists class/resource discovery in Boot's packaged environment when VFS-based features are used. It does not replace Mapper XML paths or package configuration.

The shared helper method here only reduces repeated boilerplate. Each call still constructs a separate `Configuration` and factory, never sharing a mutable configuration object across two sources.

If the two sources need different aliases, handlers, or plugins, extend each factory's setup as needed. Do not assume starter extension beans will automatically apply to manually constructed factories.

## 5. Scanning Mappers into the Right Template

```java
package example.config;

import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.annotation.MapperScans;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.sales.mapper",
                sqlSessionTemplateRef = "salesSqlSessionTemplate"
        ),
        @MapperScan(
                basePackages = "example.report.mapper",
                sqlSessionTemplateRef = "reportSqlSessionTemplate"
        )
})
public class MapperScanConfig {
}
```

An interface in `example.sales.mapper` binds to the sales template; a reporting interface binds to the reporting template. Those `...Ref` attributes are Spring bean names.

Do not keep an extra `@MapperScan("example")` on the startup class if it overlaps both groups under another configuration. Each interface should have one clear registration owner to avoid binding to the wrong template or being skipped because it was already registered.

Interface names across the two packages should also remain distinct. Two interfaces sharing the same simple name can collide on default bean names even in separate packages.

## 6. Mappers and XML for Each Source

Sales mapper:

```java
package example.sales.mapper;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface SalesOrderMapper {
    int insert(@Param("code") String code,
               @Param("amount") BigDecimal amount);
}
```

XML under `mapper/sales/`:

```xml
<mapper namespace="example.sales.mapper.SalesOrderMapper">
    <insert id="insert">
        INSERT INTO sales_order (order_code, total_amount)
        VALUES (#{code}, #{amount})
    </insert>
</mapper>
```

Reporting mapper:

```java
package example.report.mapper;

import java.math.BigDecimal;
import java.time.LocalDate;
import org.apache.ibatis.annotations.Param;

public interface DailyReportMapper {
    BigDecimal findTotal(@Param("day") LocalDate day);
}
```

XML under `mapper/report/`:

```xml
<mapper namespace="example.report.mapper.DailyReportMapper">
    <select id="findTotal" resultType="java.math.BigDecimal">
        SELECT total_amount
        FROM daily_sales_summary
        WHERE summary_date = #{day}
    </select>
</mapper>
```

XML snippets are illustrative Mapper contents; actual XML resources must include full MyBatis declarations as used by the project. Each source's schema must also be prepared accordingly.

Do not let the sales factory load the reporting folder just so every statement exists everywhere. Statements might load cleanly yet hit a database lacking the expected table or holding a same-named table with different data.

## 7. Selecting the Transaction Manager in Services

Sales write service:

```java
@Service
public class SalesOrderService {
    private final SalesOrderMapper salesOrderMapper;

    public SalesOrderService(SalesOrderMapper salesOrderMapper) {
        this.salesOrderMapper = salesOrderMapper;
    }

    @Transactional(transactionManager = "salesTransactionManager")
    public void create(String code, BigDecimal amount) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid total amount");
        }
        if (salesOrderMapper.insert(code, amount) != 1) {
            throw new IllegalStateException("Failed to create order");
        }
    }
}
```

Reporting service chooses the reporting manager if a read transaction is needed:

```java
@Transactional(
        transactionManager = "reportTransactionManager",
        readOnly = true
)
public BigDecimal findDailyTotal(LocalDate day) {
    return dailyReportMapper.findTotal(day);
}
```

Methods must be invoked through Spring's transaction proxy in normal configurations. A transaction manager annotation cannot fix a Mapper scanned into the wrong template.

`readOnly=true` expresses intent and may be leveraged by infrastructure; it does not route a Mapper to the reporting source automatically. The source is determined by the template/factory the Mapper uses or by a dedicated routing mechanism.

## 8. Cross-DataSource Transaction Limits

Suppose a service has `@Transactional("salesTransactionManager")` yet calls both a sales Mapper and a reporting write Mapper. A local JDBC transaction manager for sales does not automatically guarantee both sources commit or roll back together.

```text
Sales transaction
    +-- write salesDataSource  --> managed by sales transaction manager
    +-- write reportDataSource --> does not automatically join that JDBC transaction
```

Changing propagation or adding a second manager does not turn two independent connections into an atomic distributed transaction.

If reporting is updated from sales, architectural choices should reflect consistency requirements. For instance, you can write an outbox/event record in the same sales transaction and update the reporting source via a retryable process. If true distributed transactions are required, infrastructure and resources must support an appropriate mechanism.

What to keep clear in MyBatis configuration is the boundary of each local transaction. Never let a short annotation hide the fact that a business unit of work touches multiple independent sources.

## 9. Role and Limits of @Primary

`@Primary` helps Spring pick a preferred bean when multiple candidates of the same type exist and an injection point does not specify one. It helps when the project genuinely has a default, though it does not replace the resource linkage table.

Things `@Primary` does not do automatically include:

- Creating a factory/template for each remaining data source.
- Switching a Mapper to another data source by method name.
- Enabling A's manager to manage B's independent connections.
- Applying all `mybatis.*` properties to manual factories automatically.

Even when choosing one default source, using qualifiers on multi-source configuration beans keeps intent clear when the project adds modules or changes defaults later.

## 10. What Extra Responsibilities Come with Manual Configuration?

Once the starter no longer builds the factory, conveniences of automatic factory creation do not automatically repeat for every user-supplied factory.

Review per source:

| Config area | What to determine |
|---|---|
| MyBatis settings | Column naming, timeouts, local cache scope, and desired values |
| Mapper XML | Right path pattern without cross-loading groups |
| Aliases/TypeHandlers | Registered into the matching factory's registry |
| Plugins | Which plugins apply and whether any duplicate registration occurs |
| DatabaseIdProvider | Whether SQL needs selection by that source's database vendor |
| Starter customizers | Whether manual code intentionally invokes them |
| Migrations/schema | Which database is prepared by which tool or process |

For migrations or schema initialization scripts, multiple sources also need explicit wiring. Do not infer that a tool initializing the default source automatically prepares all remaining sources.

## 11. Fixed Sources vs. Routing DataSource Are Different Designs

This lesson uses two fixed MyBatis stacks: sales Mappers always target the sales source, and reporting Mappers always target the reporting source.

A routing datasource that selects a downstream source at runtime is a different design. It requires managing the routing context and the exact moment connections are acquired. Within a transaction, a connection already bound to the resource does not switch sources merely because the application flips a context variable.

Do not mix the two models without clearly defining transaction units. If choosing two fixed stacks, the bean wiring table should show where every Mapper goes. If choosing routing, verify route selection happens before the transaction acquires a connection.

## 12. Verify Beyond Just Application Startup

Prepare distinguishable data in both sources, such as a record existing only in sales and a report total existing only in reporting. Then test through real Mappers.

| Test | Purpose |
|---|---|
| Call a sales Mapper and a reporting Mapper | Confirm both paths reach their intended sources |
| Create sales data successfully | Confirm commit path of the sales manager |
| Run two sales operations and fail on the second | Confirm rollback within the sales source |
| Repeat similar check for any other writable source | Confirm its manager controls the right resource |
| Rename one template/factory in a test experiment | Catch bean-name references that must stay updated |
| Run the packaged build | Confirm Mapper XMLs and packages resolve on the runtime classpath |

When checking rollback, read back after the transaction ends using an independent transaction or connection. A test method wrapping everything in one outer transaction can mask the service's manager choice.

Do not merely count `DataSource` beans. Having two beans exist does not prove Mappers hit the right source or rollbacks control the right connection.

## 13. Common Errors and How to Trace Them

| Symptom | What to check |
|---|---|
| Spring cannot decide which DataSource/factory/template to pick | Qualifiers and bean references are ambiguous |
| Mapper queries the wrong database | `@MapperScan`, template, factory, and underlying DataSource |
| Statement not found | Factory loaded wrong XML folder, or namespace/statement ID mismatch |
| Table does not exist despite migrations | Migrations ran on another source or Mapper routed to wrong source |
| Write then rollback leaves data behind | Manager does not manage the same resource, call bypassed proxy, or exception swallowed |
| Only one factory gets settings/handlers | Manual configuration omitted customizations on the other factory |
| Mapper bean conflict | Overlapping scan packages or duplicate interface names |
| URL property fails to bind to pool | Wrong property contract for the instantiated DataSource class |

Trace backward from the Mapper: which scan owns the Mapper, which template the scan uses, which factory the template uses, and which data source the factory uses. Then compare the service's transaction manager against that resolved data source.

## 14. Maintainable Configuration Principles

Each data source group should have consistent bean names, Mapper packages, XML locations, and transaction managers. Use explicit references at selection points, keep registries configured per factory, and test both commits and rollbacks with real data.

When relationships are explicit, MyBatis continues to provide full control over SQL and object mapping while Spring manages sessions and transactions for the right source. The remaining design work is deciding how independent sources coordinate under business requirements.