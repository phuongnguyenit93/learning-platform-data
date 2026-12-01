# Writing XML Changelogs and Declaring Namespaces and Schemas

In Liquibase, an **XML changelog** describes the changes to be deployed to a database as structured elements. Each changeset carries an identifier and declares operations such as creating tables, adding columns, creating indexes, updating data, or executing SQL. XML supports XSD-based structural validation, making it well-suited for teams that want explicit rules and IDE tooling capable of validating elements and attributes.

This lesson belongs to the **Formats** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The goal of the module is to understand how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on writing valid XML, understanding namespaces and schemas, organizing changesets, validating before execution, and avoiding confusion between an **XML schema (XSD)** and a **database schema**.

## 1. How Does an XML Changelog Differ from SQL Migration?

Liquibase can describe changes in multiple formats such as XML, YAML, JSON, or formatted SQL. Regardless of the format used, the tool still manages changeset identity and deployment history in the database.

XML has three main advantages:

- **Explicit structure:** each operation uses a dedicated element such as createTable, addColumn, addForeignKeyConstraint, createIndex, or insert.
- **XSD-based syntax validation:** catches misspelled elements, missing required attributes, or misplaced tags early.
- **Tooling support:** IDEs commonly suggest element/attribute names and support formatting, navigation, and XML validation.

On the other hand, XML is usually more verbose than SQL/YAML and requires handling special characters. It also does not eliminate differences between PostgreSQL, MySQL, Oracle, or other DBMSs: a change that is valid according to the XSD can still fail on the target database due to data types, permissions, constraints, or transaction behavior.

## 2. Minimal Structure of an XML Changelog

The following example is a complete changelog that creates the customer table:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="001-create-customer" author="database-team">
        <createTable tableName="customer">
            <column name="id" type="BIGINT" autoIncrement="true">
                <constraints
                    primaryKey="true"
                    primaryKeyName="pk_customer"
                    nullable="false"/>
            </column>
            <column name="email" type="VARCHAR(255)">
                <constraints nullable="false"/>
            </column>
        </createTable>
    </changeSet>

</databaseChangeLog>
~~~

The main parts include:

1. **XML declaration:** the first line declares XML 1.0 and UTF-8 encoding.
2. **databaseChangeLog:** the root element containing changesets or include directives.
3. **xmlns:** places unprefixed elements into the Liquibase namespace.
4. **xmlns:xsi:** declares the xsi prefix for XML Schema instance.
5. **xsi:schemaLocation:** maps the namespace URI to the XSD definition.
6. **changeSet:** a unit of change with an id and author.
7. **createTable, column, constraints:** change types/child elements representing database operations.

An XML document must have a single root element, matching opening/closing tags, and all attributes enclosed in quotes. XML is case-sensitive: changeSet is not equivalent to changeset or ChangeSet.

Do not run a changelog solely because the IDE syntax-highlights it properly; always continue validating with the Liquibase runtime and the target database.

## 3. Declaring the Default Namespace

The following line declares the **default namespace**:

~~~xml
xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
~~~

The namespace URI is the identifier of the Liquibase XML vocabulary. With this declaration, elements such as databaseChangeLog, changeSet, and createTable (when unprefixed) all belong to the Liquibase namespace.

Example:

~~~xml
<databaseChangeLog xmlns="http://www.liquibase.org/xml/ns/dbchangelog">
    <changeSet id="002-example" author="team">
        <sql>CREATE TABLE example_table (id BIGINT PRIMARY KEY);</sql>
    </changeSet>
</databaseChangeLog>
~~~

Here, the default namespace is inherited by child elements. If you omit xmlns or declare the wrong URI, the file may still be syntactically valid XML, but Liquibase or the XML Schema validator will not recognize the required elements.

The namespace URI is **not a JDBC URL** and does not point to a database. Nor does it specify that tables will reside in the PostgreSQL schema public, app, or any other schema name.

## 4. Declaring xmlns:xsi and xsi:schemaLocation

Standard declaration:

~~~xml
xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"

xsi:schemaLocation="
    http://www.liquibase.org/xml/ns/dbchangelog
    http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd"
~~~

**xmlns:xsi** declares the xsi prefix. This prefix is used in the schemaLocation attribute, which belongs to the XML Schema instance namespace rather than the Liquibase namespace.

**xsi:schemaLocation** contains one or more **pairs** of values:

~~~text
<namespace URI> <XSD path>
~~~

In this case, the first value is the Liquibase namespace URI; the second value is the location of the XSD file describing the structure of that namespace. Spaces or newlines separate the values. If you have an additional extension namespace, you must also map a corresponding namespace/XSD pair for that extension.

Common mistakes:

- Having xsi:schemaLocation without xmlns:xsi: the XML parser reports that the xsi prefix is not bound.
- Misspelling the namespace URI: the XSD does not match the XML elements.
- Putting a changelog path in the XSD position: the validator cannot find the schema defining the structure.
- Declaring an XSD of an incompatible version: a new element/attribute may be rejected by the validator.
- Using the right namespace URI but placing an element at the wrong nesting level: the XSD still reports an error.

### latest.xsd or a Versioned XSD?

dbchangelog-latest.xsd is a familiar declaration in sample documentation and useful for learning. For repositories requiring strict version control, teams can choose a specific versioned XSD matching the Liquibase runtime version and the features being used. Always verify against the exact list of published XSDs; do not guess arbitrary XSD version names.

A newer XSD does not make an older Liquibase runtime automatically support new features, and an older XSD may not recognize attributes added in newer releases. Therefore, manage the versions of **Liquibase CLI/library, XSD, JDBC driver, DBMS, and extensions** together. When running offline, how the IDE/runtime resolves the XSD must also be checked; one tool may use bundled resources, while another may need to download the schema externally.

## 5. Distinguishing XML Schema from Database Schema

The term **schema** appears in two independent layers:

| Concept | Example | Purpose |
|---|---|---|
| XML namespace | http://www.liquibase.org/xml/ns/dbchangelog | Identifies the element vocabulary in the XML file |
| XML Schema Definition (XSD) | dbchangelog-latest.xsd | Validates the structure of the XML file |
| Database schema | public or app in PostgreSQL | Namespace containing tables, views, indexes, and database objects |
| Liquibase schema | Schema containing DATABASECHANGELOG and DATABASECHANGELOGLOCK, if configured separately | Stores deployment history metadata and execution locks |

For example, to create the app_setting table in the **database schema app**, use schemaName on the change type:

~~~xml
<changeSet id="003-create-app-setting" author="team">
    <createTable schemaName="app" tableName="app_setting">
        <column name="setting_key" type="VARCHAR(100)">
            <constraints primaryKey="true" nullable="false"/>
        </column>
    </createTable>
</changeSet>
~~~

The app schema must already exist and the deployment user must have the appropriate privileges. It can be created in an earlier changeset or via a controlled bootstrap step.

Changing the value of xsi:schemaLocation does **not** move tables into the app schema. Similarly, configuring the JDBC URL, default schema, and Liquibase schema is the responsibility of the connection/application configuration, not the XSD.

## 6. Changeset: ID, Author, File Path, and History

Each changeset has at least two important attributes, id and author:

~~~xml
<changeSet id="20261119-001-create-account" author="team">
    <createTable tableName="account">
        <column name="id" type="BIGINT">
            <constraints primaryKey="true" nullable="false"/>
        </column>
    </createTable>
</changeSet>
~~~

Liquibase typically identifies a changeset by the combination of **id, author, and changelog file path** (or logicalFilePath if configured). The DATABASECHANGELOG table records execution history, timestamps, and checksums. Therefore:

- ID and author should follow a consistent, meaningful convention and remain stable.
- Once deployed, do not arbitrarily rename or move changelogs because doing so can alter changeset identity.
- Do not modify the logic of a changeset that has already run in shared environments; usually you should create a new changeset to adjust the state.
- If a checksum mismatch occurs, investigate what content changed; do not blindly clear or refresh checksums to hide discrepancies.
- If moving an old file is unavoidable, study logicalFilePath and test on a database with existing history before proceeding.

A file can contain multiple changesets, but each changeset should be kept small, focused on a clear purpose, and independently verifiable. Do not bundle unrelated operations together just because XML allows it.

## 7. Complete Example with Preconditions and Rollback

The following example creates the customer_account table, then creates an index on email. Preconditions check the state before running, and rollback is explicitly declared.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="001-create-customer-account" author="team">
        <comment>Create customer account table</comment>

        <preConditions onFail="HALT" onError="HALT">
            <not>
                <tableExists tableName="customer_account"/>
            </not>
        </preConditions>

        <createTable tableName="customer_account">
            <column name="id" type="BIGINT" autoIncrement="true">
                <constraints
                    primaryKey="true"
                    primaryKeyName="pk_customer_account"
                    nullable="false"/>
            </column>
            <column name="email" type="VARCHAR(255)">
                <constraints nullable="false"/>
            </column>
            <column
                name="created_at"
                type="TIMESTAMP"
                defaultValueComputed="CURRENT_TIMESTAMP">
                <constraints nullable="false"/>
            </column>
        </createTable>

        <rollback>
            <dropTable tableName="customer_account"/>
        </rollback>
    </changeSet>

    <changeSet id="002-index-customer-email" author="team">
        <preConditions onFail="HALT" onError="HALT">
            <tableExists tableName="customer_account"/>
            <not>
                <indexExists
                    tableName="customer_account"
                    indexName="idx_customer_account_email"/>
            </not>
        </preConditions>

        <createIndex
            indexName="idx_customer_account_email"
            tableName="customer_account">
            <column name="email"/>
        </createIndex>

        <rollback>
            <dropIndex
                tableName="customer_account"
                indexName="idx_customer_account_email"/>
        </rollback>
    </changeSet>

</databaseChangeLog>
~~~

Reading the example in order:

1. Liquibase reads changeset 001, determines it has not run yet, and checks that the customer_account table does not exist.
2. If the condition holds, createTable executes and history is recorded. If the table already exists outside Liquibase history, HALT stops the migration so the discrepancy can be investigated.
3. Changeset 002 only runs when the table exists and the index does not yet exist.
4. When a rollback is requested, Liquibase uses the declared rollback content in the reverse order of the applied execution history.

**Rollback warning:** dropIndex usually only removes the index, whereas dropTable deletes the table and its data. Do not treat rollback blocks in XML as proof that all information can be recovered. For production, rehearsed backup/restore or forward-fix procedures are required.

Preconditions help detect invalid states; they do not replace proper changeset ordering, data migration planning, or post-deployment verification. The MARK_RAN behavior can mark a changeset as executed without applying the change, so never use it to mask structural errors.

## 8. Handling Special Characters When Embedding SQL in XML

XML reserves certain characters for markup structure. Placing a literal less-than sign or ampersand directly inside XML content can cause parser errors.

Character escaping reference:

~~~text
Original character    XML representation
&                     &amp;
<                     &lt;
>                     &gt;
"                     &quot;   (when escaping is needed in attributes)
'                     &apos;   (when escaping is needed in attributes)
~~~

Original SQL example:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE total_amount < 100
  AND status = 'PENDING';
~~~

Inside the sql element, the less-than sign must be escaped:

~~~xml
<changeSet id="004-archive-small-orders" author="team">
    <sql>
        UPDATE orders
        SET status = 'ARCHIVED'
        WHERE total_amount &lt; 100
          AND status = 'PENDING';
    </sql>
</changeSet>
~~~

An & in XML must be written as &amp; when it is part of text data. If the SQL contains many special characters or spans multiple lines, CDATA can be used:

~~~xml
<changeSet id="005-normalize-email" author="team">
    <sql><![CDATA[
        UPDATE customer_account
        SET email = LOWER(email)
        WHERE email IS NOT NULL
          AND email <> LOWER(email);
    ]]></sql>
</changeSet>
~~~

CDATA tells the XML parser to treat the enclosed content as character data rather than markup. However, you cannot place the literal CDATA closing sequence inside a CDATA section without splitting the string. CDATA also does not make SQL safe or DBMS-independent; statements, affected data, and rollback capability must still be reviewed.

XML also has a specific rule for comments: two consecutive hyphens cannot appear inside an XML comment. If you need to document the reason for a change, prefer using the comment element inside the changeset for readability and to avoid violating XML syntax.

## 9. Structured Change Types or Direct SQL?

With XML, you can combine structured change types and direct SQL.

Change type:

~~~xml
<addColumn tableName="customer_account">
    <column name="phone_number" type="VARCHAR(30)"/>
</addColumn>
~~~

Direct SQL:

~~~xml
<sql><![CDATA[
    CREATE INDEX idx_customer_created_at
    ON customer_account (created_at);
]]></sql>
~~~

| Criterion | Structured Change Type | Embedded SQL |
|---|---|---|
| Change intent | Clear from the element name | Depends on the SQL statement and comments |
| DBMS compatibility | Liquibase translates where possible | Often specific to a SQL dialect |
| Advanced database features | May lack some native options | Direct control over the statement |
| Rollback | Auto-generated for some types | Usually requires explicit rollback |
| Verification | Inspect the actual SQL generated by Liquibase | Review the SQL written by the author |

Not every change type supports automatic rollback, and not all SQL statements run inside a transaction. Transactional DDL support depends on the DBMS, version, and configuration. For migrations that update large amounts of data, account for execution duration, table locks, replication lag, and batched backfill strategies.

## 10. Contexts, Labels, and DBMS in XML

Changeset attributes can be used to restrict deployment scope or describe re-execution policies, such as dbms, contextFilter, labels, runAlways, and runOnChange when supported by the XSD/runtime.

Example specific to PostgreSQL:

~~~xml
<changeSet id="006-postgres-index" author="team" dbms="postgresql">
    <preConditions onFail="HALT">
        <tableExists tableName="customer_account"/>
    </preConditions>

    <sql><![CDATA[
        CREATE INDEX idx_customer_email_lower
        ON customer_account (LOWER(email));
    ]]></sql>

    <rollback>
        <sql>DROP INDEX idx_customer_email_lower;</sql>
    </rollback>
</changeSet>
~~~

dbms filters changesets by database engine; preconditions verify conditions before applying. Contexts and labels help select changesets by environment, purpose, or phase. They are **not** an access control mechanism, nor do they automatically guarantee that dependent changesets are all selected together. For example, if a table-creation changeset only runs in dev while a foreign-key changeset runs in production, the production migration can fail.

Attributes such as runAlways or runOnChange should only be used with a clear justification and a precise understanding of how checksums work. Never enable them merely to bypass a checksum mismatch error caused by editing history.

## 11. Organizing Multiple XML Changelogs with include and includeAll

As the number of changesets grows, split them into smaller files:

~~~text
src/main/resources/db/changelog/
├── db.changelog-master.xml
└── changes/
    ├── 0001-create-customer.xml
    ├── 0002-create-orders.xml
    └── 0003-add-foreign-key.xml
~~~

In the master changelog, use include to declare the order explicitly:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <include file="changes/0001-create-customer.xml"
             relativeToChangelogFile="true"/>
    <include file="changes/0002-create-orders.xml"
             relativeToChangelogFile="true"/>
    <include file="changes/0003-add-foreign-key.xml"
             relativeToChangelogFile="true"/>

</databaseChangeLog>
~~~

Or use includeAll when you want to load files from a directory:

~~~xml
<includeAll path="changes/" relativeToChangelogFile="true"/>
~~~

includeAll typically processes resources in alphabetical/path order; teams should use fixed-width numeric prefixes such as 0001, 0002, 0003. However, Liquibase does not automatically infer dependency graphs across tables, foreign keys, and data. When execution order must be strictly controlled, explicit include directives can be easier to review.

Each child XML changelog must declare valid namespaces/XSD just like the root changelog if it is a standalone XML document. Make sure child files are actually packaged into the JAR/image. Renaming or moving a deployed changelog requires a dedicated procedure because the file path is part of changeset identity.

## 12. Prefixed Namespaces and Extensions

In addition to the default namespace, XML allows prefixes:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<lb:databaseChangeLog
    xmlns:lb="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <lb:changeSet id="007-prefixed-xml" author="team">
        <lb:sql>CREATE TABLE prefix_demo (id BIGINT PRIMARY KEY);</lb:sql>
    </lb:changeSet>

</lb:databaseChangeLog>
~~~

The prefix lb can be changed to another name, as long as it is declared with the correct URI. If there is no default namespace, elements belonging to the Liquibase namespace must use the exact prefix.

Some extensions may provide their own namespace and XSD. Only declare additional namespaces according to the documentation of the extension compatible with your Liquibase version. Declaring a namespace does not automatically install the extension or grant feature entitlements; the runtime still needs the corresponding library and entitlement. For core changelogs, a simple default namespace is usually the most readable choice.

## 13. Verification Layers for XML and Migrations

| Layer | What Errors It Catches | Limitations |
|---|---|---|
| XML parser | Unbalanced tags, malformed quotes, invalid entities | Does not know whether database changes are valid |
| XSD validation | Invalid elements/attributes or wrong placement per schema | Does not know whether the SQL will execute on the database |
| Liquibase validate | Changelog errors detectable by that Liquibase version | Does not replace testing against real data |
| Preview SQL | Expected SQL to be executed | Does not accurately measure production load/locks/performance |
| Database test | Applicability against a representative database state | Does not guarantee all environments share identical data and permissions |
| Post-run verification | Expected schema, data, and deployment history | Operational monitoring is still required |

For example, an element named createTables (with an extra s) may be well-formed XML yet not a valid change type under the XSD. Conversely, a createTable valid under the XSD can still fail because the table already exists, privileges are missing, or an incompatible data type is used.

With the CLI configured with URL, user, driver, and changelog, you can run:

~~~bash
liquibase --changelog-file=db/changelog/db.changelog-master.xml validate
liquibase --changelog-file=db/changelog/db.changelog-master.xml status --verbose
liquibase --changelog-file=db/changelog/db.changelog-master.xml update-sql
~~~

Option and command names may vary by version; check the Liquibase version in use. validate checks the changelog, status shows pending changesets, and update-sql lets you review the SQL before running update.

After testing on PostgreSQL, you can inspect the history:

~~~sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype
FROM databasechangelog
ORDER BY orderexecuted;
~~~

DATABASECHANGELOG records history and checksums. Do not manually edit the history table or clear checksums to mask XML mistakes. If a discrepancy occurs, trace the root cause across the changelog file, database configuration, and deployed content.

## 14. Connecting XML Changelogs to Spring Boot and CI/CD

In Spring Boot, XML files are typically placed under resources and configured with:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.xml
~~~

The application requires the Liquibase dependency, the matching JDBC driver, and a datasource or dedicated Liquibase configuration. When packaging, verify that all child changelogs are included in the artifact. A configuration that works from an IDE but misses files in the JAR will still fail upon deployment.

The CI/CD pipeline should verify:

1. The XML changelog parses cleanly and namespaces/XSD match the runtime.
2. Liquibase validate succeeds against the target deployment configuration.
3. The list of changesets and generated SQL is reviewed.
4. Migrations apply cleanly from an empty database.
5. Upgrades from a database running the previous version succeed.
6. Schema, constraints, data, and the application remain compatible.
7. Rollback, backup/restore, or forward-fix procedures have been tested where needed.
8. Deployment results are verified via history tables and logs.

With multiple Spring Boot replicas, determine which process runs migrations and the order in which application instances receive traffic. Liquibase provides a deployment lock table, but it does not replace coordinated release design.

## 15. Common Errors When Writing XML Changelogs

| Symptom | Common Cause | Resolution |
|---|---|---|
| XML reports xsi prefix is unbound | Missing xmlns:xsi | Add the proper XML Schema instance namespace |
| databaseChangeLog not recognized | Missing/wrong default namespace or prefix | Verify against the dbchangelog URI |
| Element not allowed | Wrong element name/order or mismatched XSD | Fix syntax and align XSD with Liquibase runtime |
| SQL with less-than sign causes parse error | Unescaped character or missing CDATA | Use &lt; or an appropriate CDATA section |
| Cannot locate XSD | Wrong path or offline environment missing resources | Check URI, distribution bundle, and resolution mechanism |
| Child changelog not found | Wrong include path, relativeToChangelogFile, or missing file in artifact | Check path/classpath and packaged artifact |
| File rename causes changeset to re-run | File path is part of the identifier | Check DATABASECHANGELOG, logicalFilePath, and deployment history |
| Checksum mismatch | Content of an already-executed changeset was modified | Investigate the change; typically write a new corrective changeset |
| XML validate succeeds but update fails | Incompatible DBMS, permissions, data types, or table state | Test against a representative database and data |
| Rollback causes data loss | Dropping tables/columns or irreversible data transformations | Maintain backups and a tested recovery plan |

A systematic troubleshooting flow is to check sequentially: **well-formed XML → namespace/XSD → Liquibase validate → preview SQL → actual database state**. This separates document syntax errors, Liquibase metadata errors, and database execution errors.

## 16. Hands-on Exercise and Completion Checklist

On the module's lab database, complete the following steps:

1. Create an XML changelog with a UTF-8 declaration, default namespace, xmlns:xsi, and xsi:schemaLocation.
2. Write a table-creation changeset with a clear id/author; check it with validate before running.
3. Add a precondition to halt if the table already exists; test both passing and failing conditions on a disposable lab database.
4. Add a changeset to create an index and a rollback to drop the index; explain why a dropTable rollback is dangerous for data.
5. Embed a SQL statement containing a less-than operator using escaping or CDATA.
6. Split into a master changelog and child changelogs, and verify the include order.
7. Configure Spring Boot or the Liquibase CLI to point to the master XML.
8. Execute on an empty database, inspect the tables/indexes, and query DATABASECHANGELOG.
9. Introduce a namespace or XML element error on a separate copy and identify which verification layer catches it.
10. Test upgrading a database that already ran an older migration, confirming previously recorded changesets do not unexpectedly re-run.

| Pre-Merge Question | Required Evidence |
|---|---|
| Are XML declaration, root element, and UTF-8 valid? | XML parser reads successfully |
| Are xmlns, xmlns:xsi, and schemaLocation accurate? | Version-appropriate XSD validation passes |
| Are ID, author, and changelog path stable? | Already-deployed history is unmodified |
| Is SQL escaping/CDATA valid? | XML parser and preview SQL succeed |
| Are database schema and privileges right for the environment? | URL, user, and default schema verified |
| Have preconditions and rollback been tested? | Passing/failing and recovery test results |
| Do both fresh install and upgrade succeed? | Both test scenarios pass |
| Are child XML files packaged? | Actual JAR or image contents verified |
| Can deployment be tracked afterward? | DATABASECHANGELOG history and logs verified |

A good XML changelog lets others understand **what changes will run, under what conditions, where objects will be created, and how errors will be handled**. Namespaces and XSD ensure the document is structurally sound; migration safety depends on preconditions, changeset design, SQL review, rollback planning, and deployment discipline across environments. Using these layers properly makes XML a reliable format for managing database changes with Liquibase.
