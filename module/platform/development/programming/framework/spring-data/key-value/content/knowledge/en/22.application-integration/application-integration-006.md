# Kết hợp nhiều mô-đun Spring Data và tách phạm vi repository

Một ứng dụng Spring Boot có thể dùng nhiều công nghệ lưu trữ cùng lúc: JPA cho dữ liệu nghiệp vụ quan hệ, Redis cho cache hoặc dữ liệu truy cập nhanh, và Spring Data KeyValue với Map adapter cho dữ liệu tạm trong bộ nhớ. Mỗi mô-đun Spring Data cung cấp repository abstraction riêng, nhưng tất cả đều được phát hiện và đăng ký trong cùng Spring ApplicationContext.

Khi kết hợp nhiều mô-đun, cần tổ chức package và cấu hình repository scan rõ ràng để mỗi repository được gắn với đúng store. Entity cũng cần metadata phù hợp với mô-đun lưu trữ. Ở tầng ứng dụng, service có thể điều phối nhiều repository, nhưng transaction của một store không tự động bao phủ các store còn lại.

## 1. Vì sao cần tách phạm vi repository?

Giả sử một ứng dụng quản lý khách hàng, phiên làm việc và cache:

- Customer được lưu trong relational database qua Spring Data JPA.
- Session tạm được lưu trong Map adapter của Spring Data KeyValue.
- CacheEntry được lưu trong Redis qua Spring Data Redis.

Các repository đều là Spring bean và có thể được inject vào cùng một service. Tuy nhiên, chúng có mapping, query engine, adapter và vòng đời dữ liệu khác nhau.

Nếu cấu hình quét repository quá rộng hoặc không xác định rõ mô-đun, ứng dụng có thể gặp các vấn đề như:

- Repository bị phát hiện bởi cấu hình store không phù hợp.
- Một repository CRUD chung không có đủ metadata để xác định store.
- Entity được gắn nhầm annotation hoặc dùng chung metadata ngoài ý muốn.
- Hai repository có tên bean trùng nhau.
- Query method được diễn giải khác nhau giữa các mô-đun.
- Service hiểu nhầm transaction của một store bảo vệ toàn bộ thao tác đa store.

Giải pháp nền tảng là tách package repository theo store và giới hạn phạm vi scan bằng cấu hình cụ thể của từng mô-đun.

## 2. Tổ chức package theo store

Một cấu trúc package có thể như sau:

```text
com.example.application
├── customer
│   ├── Customer.java
│   └── CustomerService.java
├── session
│   ├── Session.java
│   └── SessionService.java
├── cache
│   └── CacheEntry.java
└── persistence
    ├── jpa
    │   └── CustomerRepository.java
    ├── keyvalue
    │   └── SessionRepository.java
    └── redis
        └── CacheEntryRepository.java
```

Việc tách package repository giúp mỗi cấu hình chỉ quét đúng interface thuộc store của nó. Có thể đặt entity trong package domain riêng; điều quan trọng là repository scan và mapping metadata phải được cấu hình rõ.

Một nguyên tắc dễ duy trì là:

- Repository JPA nằm trong package persistence.jpa.
- Repository KeyValue nằm trong package persistence.keyvalue.
- Repository Redis nằm trong package persistence.redis.
- Mỗi entity dùng annotation và ID type phù hợp với store.
- Service phụ thuộc vào repository interface, không thao tác trực tiếp với adapter nếu không có nhu cầu đặc biệt.

## 3. Entity cho từng mô-đun

### Entity JPA

JPA dùng annotation persistence của Jakarta Persistence:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String email;
    private String displayName;

    protected Customer() {
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
}
```

### Entity Spring Data KeyValue

KeyValue entity dùng `@KeySpace` để xác định vùng logic và `@Id` để xác định key trong keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private Long customerId;
    private String state;

    protected Session() {
    }

    public Session(String id, Long customerId, String state) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
    }

    public String getId() { return id; }
    public Long getCustomerId() { return customerId; }
    public String getState() { return state; }
}
```

### Entity Spring Data Redis

Redis repository thường dùng `@RedisHash` để xác định vùng lưu trữ cho aggregate:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;

@RedisHash("cache_entries")
public class CacheEntry {

    @Id
    private String id;

    private String payload;

    protected CacheEntry() {
    }

    public CacheEntry(String id, String payload) {
        this.id = id;
        this.payload = payload;
    }

    public String getId() { return id; }
    public String getPayload() { return payload; }
}
```

`@KeySpace`, `@Entity` và `@RedisHash` phục vụ các mapping context khác nhau. Không nên gắn nhiều annotation store-specific lên cùng một entity chỉ để tái sử dụng một class cho mọi backend. Khi cần dùng chung dữ liệu giữa các store, thường nên dùng DTO/domain model chung và các entity persistence riêng để tránh ràng buộc mapping giữa các mô-đun.

## 4. Khai báo repository riêng cho từng store

Repository JPA:

```java
package com.example.application.persistence.jpa;

import com.example.application.customer.Customer;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
}
```

Repository KeyValue:

```java
package com.example.application.persistence.keyvalue;

import com.example.application.session.Session;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository extends KeyValueRepository<Session, String> {
}
```

Repository Redis:

```java
package com.example.application.persistence.redis;

import com.example.application.cache.CacheEntry;
import org.springframework.data.repository.CrudRepository;

public interface CacheEntryRepository extends CrudRepository<CacheEntry, String> {
}
```

`JpaRepository` là abstraction riêng của JPA; `KeyValueRepository` là abstraction của Spring Data KeyValue. Redis repository có thể dùng `CrudRepository` cùng metadata Redis trên domain type và cấu hình Redis repository scan. Trong ứng dụng có nhiều Spring Data module, cần giúp infrastructure nhận diện rõ repository thuộc store nào thay vì dựa vào một interface CRUD chung không có chỉ dấu.

## 5. Giới hạn repository scan bằng cấu hình cụ thể

Khai báo mỗi repository scan với package hoặc marker class riêng:

```java
import com.example.application.persistence.keyvalue.SessionRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = SessionRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

```java
import com.example.application.persistence.jpa.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
public class JpaRepositoryConfiguration {
}
```

```java
import com.example.application.persistence.redis.CacheEntryRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackageClasses = CacheEntryRepository.class)
public class RedisRepositoryConfiguration {
}
```

`basePackageClasses` dùng package chứa class được chỉ định làm phạm vi quét. Có thể dùng `basePackages` với tên package dạng chuỗi; marker class giúp refactor package an toàn hơn vì compiler có thể kiểm tra class tham chiếu.

`@EnableMapRepositories` là cấu hình repository cho Map adapter của Spring Data KeyValue. Nếu ứng dụng dùng một KeyValue adapter khác, hãy dùng cấu hình repository tương ứng với adapter/module đó và kiểm tra tài liệu phiên bản đang dùng.

Tránh đặt cả ba repository trong cùng một package gốc rồi để nhiều cấu hình scan cùng quét toàn bộ package đó. Khi scan chồng lấn, repository có thể bị đăng ký sai hoặc tạo xung đột infrastructure.

## 6. Strict repository configuration mode

Khi classpath có nhiều Spring Data module, Spring Data có thể sử dụng strict repository configuration mode để xác định repository thuộc store nào. Việc nhận diện có thể dựa trên:

- Repository kế thừa interface đặc thù của module, ví dụ `JpaRepository` hoặc `KeyValueRepository`.
- Domain type mang annotation đặc thù của store, ví dụ `@Entity` hoặc `@RedisHash`.
- Phạm vi repository scan được cấu hình cho module cụ thể.

Không nên giả định một interface chỉ kế thừa `CrudRepository<T, ID>` luôn đủ để Spring xác định duy nhất store khi có nhiều module cùng hiện diện. Hãy dùng interface đặc thù hoặc metadata domain thích hợp, đồng thời giới hạn scan.

Nếu Spring log cảnh báo không xác định được store assignment, kiểm tra lần lượt repository interface, annotation domain và package scan. Đừng giải quyết bằng cách thêm annotation store một cách tùy tiện lên entity.

## 7. Tránh xung đột tên bean và injection

Repository được đăng ký thành Spring bean. Nếu các package khác nhau có repository interface cùng tên đơn giản, tên bean mặc định có thể xung đột. Nên đặt tên interface có ngữ nghĩa rõ, chẳng hạn `CustomerJpaRepository`, `SessionRepository` và `CacheEntryRedisRepository`, hoặc cấu hình bean naming khi thực sự cần.

Service có thể inject từng repository theo kiểu:

```java
@Service
public class SessionApplicationService {

    private final CustomerRepository customers;
    private final SessionRepository sessions;
    private final CacheEntryRepository cacheEntries;

    public SessionApplicationService(
            CustomerRepository customers,
            SessionRepository sessions,
            CacheEntryRepository cacheEntries) {
        this.customers = customers;
        this.sessions = sessions;
        this.cacheEntries = cacheEntries;
    }
}
```

Trong ví dụ, tên interface khác nhau nên constructor injection không cần qualifier. Nếu có nhiều bean cùng kiểu hoặc nhiều transaction manager, dùng `@Qualifier` để chỉ rõ bean mong muốn thay vì phụ thuộc vào thứ tự khởi tạo.

## 8. Điều phối nhiều repository ở tầng service

Service có thể kết hợp các store trong một use case:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;

public record RegistrationResult(Long customerId, String sessionId) {
}

@Service
public class RegistrationService {

    private final CustomerRepository customers;
    private final SessionRepository sessions;
    private final CacheEntryRepository cacheEntries;

    public RegistrationService(
            CustomerRepository customers,
            SessionRepository sessions,
            CacheEntryRepository cacheEntries) {
        this.customers = customers;
        this.sessions = sessions;
        this.cacheEntries = cacheEntries;
    }

    public RegistrationResult register(String email, String name) {
        Customer customer = customers.save(new Customer(email, name));

        String sessionId = UUID.randomUUID().toString();
        sessions.save(new Session(sessionId, customer.getId(), "ACTIVE"));

        cacheEntries.save(new CacheEntry(
            "customer:" + customer.getId(),
            name
        ));

        return new RegistrationResult(customer.getId(), sessionId);
    }
}
```

Service chịu trách nhiệm điều phối use case và chuyển dữ liệu cần thiết giữa các store. Entity JPA, KeyValue và Redis vẫn có mapping riêng; không nên truyền entity persistence của một store trực tiếp vào repository của store khác.

Ví dụ trên minh họa luồng điều phối đơn giản. Trong ứng dụng thực tế, cần xác định cách xử lý nếu lưu Customer thành công nhưng lưu Session hoặc CacheEntry thất bại. Có thể cần bù trừ thao tác đã hoàn tất, retry idempotent hoặc phát sự kiện qua một cơ chế bền vững phù hợp.

## 9. Transaction không tự bao phủ nhiều store

`@Transactional` áp dụng transaction manager được chọn cho method. Nếu method gọi JPA repository, KeyValue repository và Redis repository, không có nghĩa cả ba thao tác tự động tham gia cùng một transaction.

Ví dụ:

```java
@Transactional(transactionManager = "jpaTransactionManager")
public RegistrationResult register(...) {
    // JPA operation có thể tham gia JPA transaction.
    // Map KeyValue operation không tự động tham gia transaction đó.
    // Redis operation cũng cần cơ chế transaction riêng nếu được hỗ trợ.
}
```

Các điểm cần xác định:

- Transaction manager nào được dùng cho method?
- Adapter nào thực sự tham gia transaction manager đó?
- Các store có hỗ trợ transaction không, và phạm vi transaction là gì?
- Nếu store thứ hai thất bại sau khi store thứ nhất commit, ứng dụng phục hồi thế nào?
- Side effect bên ngoài như gửi email hoặc gọi HTTP có được thực hiện sau commit không?

Map adapter trong bộ nhớ không mặc nhiên có transaction manager để rollback. Redis transaction cũng cần cấu hình và có semantics riêng; không nên coi nó tương đương JPA transaction. Transaction phân tán giữa nhiều resource đòi hỏi hạ tầng và cấu hình chuyên biệt, không tự xuất hiện chỉ vì các repository cùng nằm trong một service method.

Với use case cần nhất quán giữa nhiều store, cân nhắc thiết kế saga/compensation hoặc transactional outbox trên một store bền vững. Outbox không nên chỉ lưu trong Map nếu mục tiêu là khôi phục thông điệp sau khi tiến trình dừng.

## 10. Khác biệt query và mapping giữa các module

Không nên giả định cùng một query method hoặc cùng một annotation có ý nghĩa giống nhau trên mọi store:

| Khía cạnh | Spring Data JPA | Spring Data KeyValue | Spring Data Redis |
|---|---|---|---|
| Metadata entity | `@Entity`, mapping JPA | `@KeySpace`, `@Id` | `@RedisHash`, `@Id` |
| Repository phổ biến | `JpaRepository` | `KeyValueRepository` | `CrudRepository` với Redis mapping |
| Store | Relational database | KeyValue adapter, ví dụ Map | Redis |
| Query execution | JPA provider/database | KeyValue query engine/adapter | Redis repository query support |
| Transaction | JPA transaction manager | Phụ thuộc adapter | Phụ thuộc Redis transaction configuration |
| Durability | Theo database | Map trong JVM thường không bền | Theo cấu hình Redis persistence |

Ví dụ, derived query trong JPA có thể được dịch thành SQL bởi provider; query trong KeyValue được xử lý bởi query engine và adapter; Redis repository có những giới hạn riêng theo cách mapping và index của Redis. Cần đọc tài liệu của module tương ứng khi thiết kế truy vấn phức tạp.

## 11. Kiểm thử repository scan và cách ly store

Một integration test của ứng dụng đa store nên xác nhận mỗi repository hoạt động với đúng backend và không bị scan chéo:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MultiStoreRepositoryIntegrationTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    SessionRepository sessions;

    @Autowired
    CacheEntryRepository cacheEntries;

    @Test
    void repositoriesUseTheirConfiguredStores() {
        Customer customer = customers.save(
            new Customer("test@example.test", "Test User")
        );

        Session session = sessions.save(new Session(
            "session-test-1", customer.getId(), "ACTIVE"
        ));

        CacheEntry entry = cacheEntries.save(new CacheEntry(
            "customer:" + customer.getId(), "Test User"
        ));

        assertThat(customers.findById(customer.getId())).isPresent();
        assertThat(sessions.findById(session.getId())).isPresent();
        assertThat(cacheEntries.findById(entry.getId())).isPresent();
    }
}
```

Test này cần test infrastructure cho cả ba backend: relational database, Map adapter và Redis. Nếu môi trường test không có Redis, có thể thay bằng test container hoặc profile integration phù hợp; không nên thay bằng mock rồi kết luận repository scan và mapping backend đã đúng.

Các test nên bổ sung:

1. Application context khởi động mà không có lỗi repository assignment hoặc bean name conflict.
2. Mỗi repository ghi và đọc được entity qua đúng store.
3. KeyValue repository dùng đúng keyspace và ID.
4. Entity JPA và Redis không bị KeyValue mapping xử lý nhầm.
5. Transaction manager được chọn đúng cho thao tác thuộc store tương ứng.
6. Lỗi một store được xử lý theo chính sách bù trừ/retry đã định.
7. Test cleanup không xóa nhầm dữ liệu store khác.

## 12. Lỗi thường gặp

**Để mọi repository trong một package scan chung.** Nhiều module có thể cùng phát hiện repository; hãy giới hạn scan theo package hoặc marker class.

**Dùng một `CrudRepository` chung cho tất cả store mà không có metadata.** Trong strict mode, Spring có thể không xác định được store. Dùng interface đặc thù hoặc domain annotation phù hợp.

**Gắn nhiều annotation persistence lên cùng entity để tái sử dụng.** Điều này làm mapping khó đoán và gắn chặt domain với nhiều store. Tách persistence model khi cần.

**Cho rằng `@Transactional` bảo vệ mọi repository được gọi trong method.** Transaction manager chỉ quản lý resource tham gia vào nó.

**Cho rằng Map KeyValue có durability như database.** Map adapter trong JVM thường mất dữ liệu khi tiến trình kết thúc.

**Dùng query method giống nhau mà không xét semantics từng store.** Query engine và khả năng backend khác nhau.

**Không kiểm tra bean name và transaction manager.** Nhiều mô-đun có thể tạo bean cùng tên hoặc nhiều manager cùng kiểu; dùng tên/qualifier tường minh.

## 13. Checklist tích hợp nhiều Spring Data module

- Mỗi store có package repository riêng.
- Mỗi mô-đun dùng cấu hình repository scan riêng và phạm vi rõ ràng.
- Repository dùng abstraction đặc thù hoặc metadata domain giúp nhận diện store.
- Entity dùng annotation và ID type đúng với module.
- Không gắn nhiều mapping annotation store-specific lên cùng persistence entity nếu không có thiết kế rõ.
- Repository bean có tên phân biệt và được inject đúng.
- Transaction manager được chỉ định rõ khi có nhiều manager.
- Không giả định transaction một store bao phủ store khác.
- Có chiến lược xử lý partial failure, retry và compensation.
- Integration test xác minh từng repository ghi/đọc đúng backend.
- Đã đánh giá durability và khả năng query riêng của từng store.

Kết hợp nhiều mô-đun Spring Data hiệu quả khi ranh giới repository, entity mapping và transaction được thể hiện rõ trong cấu hình. Tách package scan theo store, dùng repository abstraction phù hợp và để service điều phối các use case sẽ giúp ứng dụng tận dụng nhiều backend mà vẫn kiểm soát được hành vi và giới hạn của từng mô-đun.
