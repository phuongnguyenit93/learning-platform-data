# Tổ chức mã nguồn cấu hình, mô hình, repository và dịch vụ

## Mục tiêu

Một ứng dụng sử dụng Spring Data KeyValue cần có cấu trúc mã nguồn đủ rõ để tách phần mô hình dữ liệu, cấu hình truy cập, repository và logic nghiệp vụ. Cách tổ chức này giúp nhóm phát triển xác định nơi khai báo keyspace, nơi cấu hình adapter, nơi thực hiện thao tác dữ liệu và nơi áp dụng quy tắc nghiệp vụ.

Trong module `SPRING_DATA_KEY_VALUE`, chúng ta thực hành với entity, keyspace, `KeyValueTemplate` và repository trên dữ liệu dạng khóa–giá trị. Ví dụ xuyên suốt bài này là một ứng dụng quản lý khách hàng nhỏ dùng Map adapter trong bộ nhớ. Ứng dụng minh họa cách dựng một project Spring Boot, khai báo entity `Customer`, tạo repository và service, rồi đưa service vào REST controller.

Map adapter giúp chạy ví dụ mà không cần cài đặt máy chủ cơ sở dữ liệu. Dữ liệu chỉ nằm trong bộ nhớ của tiến trình, vì vậy khi ứng dụng khởi động lại, các bản ghi thường mất đi. Đây là đặc điểm cần được tính đến ngay khi chọn cấu trúc project và cách cấu hình.

## 1. Khởi tạo project

Có thể tạo project từ Spring Initializr hoặc từ một cấu trúc Gradle/Maven có sẵn. Ví dụ dưới đây giả định Java 17 trở lên và Spring Boot 3.x. Hãy chọn phiên bản Spring Boot đang được project sử dụng và để dependency management của Spring Boot quản lý phiên bản Spring Data tương thích.

Với Gradle, phần dependency có thể khai báo như sau:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.data:spring-data-keyvalue'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Nếu project dùng Maven, thêm các dependency tương ứng vào `pom.xml` và sử dụng Spring Boot parent hoặc BOM để quản lý phiên bản. Không nên tự chọn một phiên bản Spring Data KeyValue lệch khỏi release train mà Spring Boot đang quản lý.

Các điểm cần kiểm tra khi khởi tạo:

- JDK đáp ứng yêu cầu của phiên bản Spring Boot đã chọn.
- Dependency `spring-data-keyvalue` có mặt trên classpath để sử dụng API KeyValue và Map repositories.
- Spring Web chỉ cần thiết nếu ứng dụng cung cấp HTTP endpoint; phần repository và service có thể chạy mà không cần web layer.
- Không cần cấu hình URL, username hoặc password của database khi ví dụ chỉ sử dụng Map adapter trong bộ nhớ.

Tên artifact và cách quản lý phiên bản có thể thay đổi theo dòng Spring Boot/Spring Data. Hãy để BOM của project quyết định phiên bản tương thích, sau đó kiểm tra lại package API nếu đang nâng cấp giữa các dòng lớn.

## 2. Tổ chức package và trách nhiệm từng lớp

Một cấu trúc đơn giản có thể như sau:

```text
src/main/java/com/example/keyvaluestore/
├── KeyValueApplication.java
├── config/
│   └── KeyValueConfiguration.java
├── model/
│   └── Customer.java
├── repository/
│   └── CustomerRepository.java
├── service/
│   └── CustomerService.java
└── web/
    └── CustomerController.java

src/main/resources/
└── application.properties
```

| Package hoặc file | Trách nhiệm |
| --- | --- |
| `KeyValueApplication` | Điểm vào Spring Boot và component scan từ package gốc. |
| `config` | Khai báo hạ tầng KeyValue, adapter và cơ chế tạo repository. |
| `model` | Khai báo entity, ID, keyspace và các thuộc tính dữ liệu. |
| `repository` | Khai báo interface truy cập và truy vấn theo mô hình nghiệp vụ. |
| `service` | Điều phối thao tác dữ liệu và thực thi quy tắc nghiệp vụ. |
| `web` | Nhận HTTP request, gọi service và chuyển kết quả thành HTTP response. |
| `resources` | Chứa cấu hình ứng dụng như tên ứng dụng hoặc cổng HTTP. |

Đặt lớp ứng dụng ở package gốc giúp component scan bao phủ các package con. Cấu hình `@EnableMapRepositories` cũng cần quét đúng package chứa repository interface. Khi project lớn hơn, có thể chia theo feature, chẳng hạn `customer`, `order`, `catalog`, nhưng vẫn nên giữ ranh giới rõ ràng giữa mô hình, truy cập dữ liệu và nghiệp vụ.

## 3. Tạo lớp ứng dụng Spring Boot

Lớp chính khởi chạy Spring Application Context:

```java
package com.example.keyvaluestore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@SpringBootApplication` kết hợp cấu hình, auto-configuration và component scanning. Vì lớp này nằm ở package gốc `com.example.keyvaluestore`, Spring có thể tìm các component trong `config`, `service` và `web`.

## 4. Khai báo entity và keyspace

Entity mô tả dữ liệu được lưu. `@Id` đánh dấu thuộc tính định danh; `@KeySpace` đặt tên keyspace để nhóm các value thuộc cùng loại.

```java
package com.example.keyvaluestore.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
        // Constructor mặc định phục vụ cơ chế ánh xạ.
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Trong ví dụ này, `customers` là keyspace và `id` là key của từng khách hàng. Ta dùng ID dạng chuỗi do ứng dụng cung cấp để tập trung vào cách ánh xạ. Ở ứng dụng thực tế, cần chọn một chính sách cấp ID phù hợp, bảo đảm ID duy nhất trong keyspace và xử lý trường hợp client gửi ID trùng.

Không nên đặt logic gọi repository hoặc xử lý HTTP trong entity. Entity nên giữ dữ liệu và hành vi thuộc về mô hình miền; các thao tác lưu trữ được giao cho repository/service.

## 5. Cấu hình Map repositories

Với Map repositories, Spring Data cung cấp `@EnableMapRepositories` để kích hoạt việc tạo repository dựa trên Map adapter.

```java
package com.example.keyvaluestore.config;

import com.example.keyvaluestore.repository.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = CustomerRepository.class)
public class KeyValueConfiguration {
}
```

`basePackageClasses` chỉ rõ package chứa repository cần quét và tránh phải viết tên package dạng chuỗi. Spring Data đăng ký hạ tầng Map repository cho các interface phù hợp trong package đó.

Với cách cấu hình này, ứng dụng có thể inject `CustomerRepository` trực tiếp. Không cần tự tạo thêm một `MapKeyValueAdapter` riêng cho cùng repository. Nếu đồng thời tạo một `KeyValueTemplate` với adapter mới, template đó có thể dùng một Map store khác với store mà repository đang sử dụng. Khi cần dùng template và repository cùng làm việc trên một kho dữ liệu, hãy cấu hình chúng chia sẻ đúng adapter/store theo API của phiên bản đang dùng.

## 6. Khai báo repository

Repository biểu diễn các thao tác dữ liệu theo kiểu nghiệp vụ. Ví dụ, `CustomerRepository` kế thừa `CrudRepository` để nhận các thao tác CRUD cơ bản:

```java
package com.example.keyvaluestore.repository;

import java.util.List;
import com.example.keyvaluestore.model.Customer;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

Tham số kiểu thứ nhất là entity `Customer`; tham số thứ hai là kiểu ID `String`. Spring Data cung cấp implementation cho các phương thức kế thừa như `save`, `findById`, `findAll` và `deleteById`. Phương thức `findByEmail` thể hiện ý định tìm khách hàng theo thuộc tính email.

Truy vấn dẫn xuất phụ thuộc query creator, query engine và adapter được cấu hình. Với Map adapter, việc lọc theo thuộc tính có thể cần duyệt các value trong bộ nhớ. Đừng suy luận rằng một phương thức repository sẽ tự tạo chỉ mục hoặc có chi phí tương tự truy vấn trên một database chuyên dụng.

## 7. Đặt logic nghiệp vụ trong service

Service là lớp điều phối giữa web layer và repository. Nó có thể kiểm tra dữ liệu đầu vào, áp dụng quy tắc nghiệp vụ, kết hợp nhiều thao tác và quyết định cách xử lý trường hợp không tìm thấy entity.

```java
package com.example.keyvaluestore.service;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import com.example.keyvaluestore.model.Customer;
import com.example.keyvaluestore.repository.CustomerRepository;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer create(Customer customer) {
        if (customer.getId() == null || customer.getId().isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
        return customers.save(customer);
    }

    public Optional<Customer> findById(String id) {
        return customers.findById(id);
    }

    public List<Customer> findAll() {
        List<Customer> result = new ArrayList<>();
        customers.findAll().forEach(result::add);
        return result;
    }

    public List<Customer> findByEmail(String email) {
        return customers.findByEmail(email);
    }

    public void deleteById(String id) {
        customers.deleteById(id);
    }
}
```

Ví dụ kiểm tra ID để làm rõ rằng ứng dụng đang dùng ID do caller cung cấp. Đây mới là kiểm tra tối thiểu; hệ thống thực tế có thể cần xác thực email, kiểm tra quyền truy cập, chuẩn hóa dữ liệu và xử lý ID đã tồn tại. Cũng cần quyết định rõ `save` là tạo mới hay cập nhật theo quy tắc của ứng dụng.

`findAll()` trong ví dụ chuyển `Iterable` mà `CrudRepository` trả về thành `List` để controller dễ chuyển đổi kết quả. Với tập dữ liệu lớn, không nên mặc định tải toàn bộ dữ liệu vào bộ nhớ; cần thiết kế phân trang hoặc API truy vấn phù hợp với khả năng của adapter.

## 8. Tạo REST controller

Controller chỉ xử lý giao thức HTTP và gọi service. Không nên đặt truy vấn trực tiếp hoặc quy tắc nghiệp vụ phức tạp trong controller.

```java
package com.example.keyvaluestore.web;

import java.util.List;
import com.example.keyvaluestore.model.Customer;
import com.example.keyvaluestore.service.CustomerService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    public CustomerController(CustomerService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Customer> create(@RequestBody Customer customer) {
        return ResponseEntity.ok(service.create(customer));
    }

    @GetMapping("/{id}")
    public ResponseEntity<Customer> findById(@PathVariable String id) {
        return service.findById(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    @GetMapping
    public List<Customer> findAll() {
        return service.findAll();
    }

    @GetMapping("/by-email")
    public List<Customer> findByEmail(@RequestParam String email) {
        return service.findByEmail(email);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.deleteById(id);
        return ResponseEntity.noContent().build();
    }
}
```

Đây là API minh họa cho luồng request → controller → service → repository. Ứng dụng thực tế nên dùng DTO để kiểm soát dữ liệu đầu vào/đầu ra, tránh để entity lưu trữ trở thành hợp đồng API lâu dài. Có thể bổ sung `@Valid`, xử lý exception tập trung và trả mã HTTP phù hợp cho lỗi trùng ID hoặc dữ liệu không hợp lệ.

## 9. Cấu hình ứng dụng

Với Map adapter, cấu hình tối thiểu trong `src/main/resources/application.properties` có thể chỉ gồm:

```properties
spring.application.name=key-value-store
server.port=8080
```

Không có thuộc tính kết nối database vì dữ liệu đang nằm trong Map của tiến trình. Nếu project chuyển sang một adapter kết nối dịch vụ bên ngoài, cấu hình endpoint, thông tin xác thực, timeout và các tùy chọn kết nối cần được đặt trong cấu hình môi trường phù hợp; không ghi bí mật trực tiếp vào source code.

## 10. Khi cần dùng KeyValueTemplate trực tiếp

Repository phù hợp với CRUD và truy vấn theo interface. Khi service cần điều khiển thao tác mức thấp hoặc cần gọi API của `KeyValueOperations`, có thể cấu hình `KeyValueTemplate` trực tiếp.

Ví dụ cấu hình tối giản cho một ứng dụng chọn template làm API truy cập chính:

```java
package com.example.keyvaluestore.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class TemplateConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Service có thể inject `KeyValueOperations`:

```java
package com.example.keyvaluestore.service;

import java.util.Optional;
import com.example.keyvaluestore.model.Customer;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerTemplateService {

    private final KeyValueOperations operations;

    public CustomerTemplateService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer insert(Customer customer) {
        return operations.insert(customer.getId(), customer);
    }

    public Optional<Customer> find(String id) {
        return operations.findById(id, Customer.class);
    }

    public void delete(String id) {
        operations.delete(id, Customer.class);
    }
}
```

Hai đoạn code này mô tả cách wiring template trực tiếp. Nếu project đang bật `@EnableMapRepositories`, không nên thêm cấu hình template độc lập một cách máy móc rồi giả định cả hai cùng dùng một Map. Hãy chọn một cách cấu hình làm nguồn chính hoặc cấu hình chia sẻ adapter/store một cách tường minh theo API của release train đang sử dụng.

## 11. Luồng xử lý và cách kiểm tra ứng dụng

Khi một request tạo khách hàng đến `/customers`, luồng xử lý đi qua các bước:

```mermaid
sequenceDiagram
    participant Client
    participant Controller
    participant Service
    participant Repository
    participant Map as Map adapter
    Client->>Controller: POST /customers
    Controller->>Service: create(customer)
    Service->>Service: Kiểm tra ID
    Service->>Repository: save(customer)
    Repository->>Map: Ghi value theo keyspace và ID
    Map-->>Repository: Kết quả lưu
    Repository-->>Service: Customer
    Service-->>Controller: Customer
    Controller-->>Client: HTTP response
```

Có thể kiểm tra project theo thứ tự:

1. Xác nhận ứng dụng khởi động và Spring tạo được bean `CustomerRepository`.
2. Gửi request tạo khách hàng với ID, tên và email.
3. Đọc lại khách hàng theo ID để xác nhận dữ liệu được lưu trong Map.
4. Thử truy vấn theo email và xóa khách hàng.
5. Khởi động lại ứng dụng để quan sát dữ liệu trong Map được tạo mới và các bản ghi trước đó không còn.

Ví dụ request:

```http
POST /customers
Content-Type: application/json

{
  "id": "customer-42",
  "fullName": "Nguyen An",
  "email": "an@example.com"
}
```

Sau khi tạo, có thể gọi `GET /customers/customer-42`. Dữ liệu minh họa không được xem là dữ liệu bền vững. Trong môi trường kiểm thử, nên tạo dữ liệu đầu vào rõ ràng cho từng test và không phụ thuộc vào thứ tự chạy test hoặc trạng thái Map từ lần chạy trước.

## 12. Những lưu ý khi mở rộng project

Khi ứng dụng phát triển, cần xem xét một số điểm sau:

- **Phạm vi package scan:** bảo đảm repository nằm trong package mà `@EnableMapRepositories` quét và service/controller nằm trong vùng component scan.
- **Một nguồn cấu hình rõ ràng:** tránh tạo nhiều Map adapter độc lập nếu các service cần nhìn thấy cùng một dữ liệu.
- **ID và keyspace:** chọn ID ổn định, quy định cách xử lý ID trùng và giữ tên keyspace nhất quán.
- **Truy vấn:** kiểm tra query method thực sự được adapter hỗ trợ và đo chi phí khi số lượng value tăng.
- **Kiểm thử:** kiểm tra CRUD, trường hợp không tìm thấy, ID không hợp lệ và hành vi dữ liệu sau khi tạo lại application context.
- **Độ bền:** nếu dữ liệu phải tồn tại qua restart hoặc được chia sẻ giữa nhiều instance, chọn backend có đặc tính lưu trữ phù hợp và adapter tương ứng.
- **Bảo mật:** không để controller công khai mọi thao tác dữ liệu mà thiếu xác thực, phân quyền và kiểm tra đầu vào khi ứng dụng được triển khai thực tế.

Map adapter là lựa chọn gọn cho học tập và thử nghiệm mô hình repository. Khi chuyển sang backend khác, có thể giữ lại entity, service và một phần repository API nếu adapter hỗ trợ, nhưng phải kiểm tra lại cấu hình, khả năng truy vấn, ngữ nghĩa cập nhật và đặc tính vận hành.

## Kết luận

Một project Spring Data KeyValue dễ bảo trì khi mỗi lớp có một trách nhiệm rõ ràng: entity mô tả dữ liệu và keyspace; cấu hình kích hoạt adapter/repository; repository cung cấp API truy cập; service điều phối nghiệp vụ; controller tiếp nhận HTTP request. Cấu trúc package và component scan cần được thiết kế thống nhất để Spring tạo đúng các bean.

Với Map adapter, ứng dụng có thể chạy mà không cần máy chủ dữ liệu, nhưng dữ liệu chỉ tồn tại trong bộ nhớ của tiến trình. `KeyValueTemplate` và Map repositories là hai cách truy cập cần được wiring có chủ đích; khi dùng đồng thời, phải bảo đảm chúng chia sẻ cùng store nếu muốn nhìn thấy cùng dữ liệu. Khi yêu cầu về độ bền, truy vấn hoặc chia sẻ dữ liệu tăng lên, hãy đánh giá backend và adapter trước khi mở rộng ứng dụng.
