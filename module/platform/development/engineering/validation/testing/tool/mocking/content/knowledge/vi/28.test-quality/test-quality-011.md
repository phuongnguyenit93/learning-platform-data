# Đánh giá khoảng trống mà mock có thể che khuất bằng kiểm thử bổ sung

## 1. Khi unit test đều xanh nhưng sản phẩm vẫn lỗi

Một dịch vụ tính tổng đơn hàng cần lấy thuế suất từ nhà cung cấp ngoài. Unit test cấu hình:

~~~java
when(taxRates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

TaxBill bill = service.calculate(
        "VN", new BigDecimal("100.00"));

assertEquals(
        new BigDecimal("110.00"),
        bill.total());
~~~

Test này có giá trị: nó chứng minh **logic tính tiền của service**, khi cộng tác viên trả thuế suất `0.10`, cho kết quả `110.00`. Tuy nhiên production có thể vẫn lỗi vì:

- Adapter gọi sai URL hoặc HTTP method.
- Provider gửi JSON `{"tax_rate":"0.10"}`, nhưng adapter chờ field `rate`.
- Provider trả số thuế suất ở định dạng khác với giả định.
- HTTP `503`, timeout, `429` hoặc body lỗi không được xử lý đúng.
- Header xác thực hoặc `Accept` sai.
- Cấu hình base URL khác giữa test và production.
- Một tính toán đúng trong bộ nhớ nhưng trạng thái không được commit vào database.
- Hai request đồng thời vượt qua kiểm tra trùng rồi tạo hai tác động ngoài.

**Một mock có thể làm kiểm thử đơn vị trở nên xác định và nhanh hơn, nhưng nó cũng thay thế phần hành vi thật của dependency bằng điều mà người viết test tin là đúng.** Nếu giả định ấy sai, mock vẫn có thể trả phản hồi “đẹp” và test vẫn xanh.

Bài thuộc chương **Chất lượng bài kiểm thử** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Phạm vi module là thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; kiểm tra tương tác vừa đủ để test không dễ vỡ khi refactor. Chủ đề trực tiếp ở đây là **đánh giá khoảng trống mà mock có thể che khuất bằng kiểm thử bổ sung**.

Kết thúc bài, bạn có thể:

1. Nêu chính xác **một unit test dùng mock chứng minh điều gì và không chứng minh điều gì**.
2. Lập bảng rủi ro theo ranh giới service, adapter, giao thức, database, concurrency và cấu hình.
3. Chọn **unit test, adapter/contract test, integration test, component test hoặc end-to-end test** cho từng khoảng trống.
4. Viết các test Mockito kiểm tra logic nghiệp vụ mà không khởi tạo hạ tầng ngoài.
5. Thêm test với **HTTP client thật và server loopback** để phát hiện lỗi URL, header, HTTP status và định dạng JSON.
6. Nhận ra cả mock HTTP server cũng là một **mô hình** cần đối chiếu với hợp đồng provider thật.
7. Thiết kế kiểm thử cho database, transaction, idempotency, timeout, retry và concurrency mà không coi verify(mock) là bằng chứng hệ thống thật đã hoạt động.
8. Dùng risk-based testing, mutation testing và kiểm tra bất biến để tìm vùng chưa được bao phủ.
9. Tránh thay hết mock bằng E2E chậm, đồng thời tránh một bộ test toàn mock tạo cảm giác an toàn giả.

## 2. Bằng chứng từ một phép verify có giới hạn ở đâu?

Xét đoạn:

~~~java
verify(payments).charge(
        eq("ORD-7"),
        eq(new BigDecimal("100.00")));
~~~

Nó chứng minh rằng **Mockito mock** đã nhận một lời gọi phù hợp. Nó không chứng minh:

- Client HTTP đã serialize đúng request.
- Server thanh toán đã nhận được request.
- Payment được thực hiện duy nhất một lần ngoài hệ thống.
- Transaction database đã commit.
- Consumer khác đã nhận event.
- Network timeout/cancellation được xử lý đúng.
- API key và base URL production hợp lệ.

Tương tự:

~~~java
verify(repository).save(expected);
~~~

chỉ chứng minh method `save` của mock được gọi với một argument khớp. **Không** chứng minh ORM mapping, unique constraint, isolation level hay dữ liệu được ghi bền vững.

Đây không phải nhược điểm khiến Mockito “không nên dùng”. Đó là **ranh giới mục tiêu của một unit test**. Lỗi xuất hiện khi nhóm phát triển **diễn giải vượt quá bằng chứng** mà unit test cung cấp.

### 2.1. Phát biểu đúng và phát biểu quá mức

| Kết quả test | Kết luận đúng | Kết luận vượt quá dữ kiện |
| --- | --- | --- |
| `when(rates.rateFor("VN")).thenReturn(0.10)` + assert total | Service tính tổng đúng nếu port trả rate 0.10 | Provider thật luôn trả 0.10 dưới đúng kiểu dữ liệu |
| `verify(gateway).charge(...)` | Service yêu cầu gọi cổng thanh toán | Giao dịch thật đã thành công |
| `verify(repo).save(receipt)` | Service phát lệnh lưu | DB chắc chắn đã commit |
| `verify(publisher).publish(event)` | Service đã phát lời gọi publish lên port | Event đã tới broker và consumer |
| Stub exception + assert fallback | Service có đường xử lý lỗi được mô phỏng | HTTP timeout và retry thực đã được kiểm chứng |
| Fake `HashMap` trả dữ liệu đã lưu | Logic lưu/tìm tuần tự hoạt động với fake | SQL transaction và concurrent update đúng |

### 2.2. “Test xanh” không phải một tính chất chung của toàn hệ thống

Một bài test trả lời **một câu hỏi đã thiết kế** trong một môi trường xác định. Chất lượng của suite là tổng hợp những bằng chứng bổ sung nhau, không đơn giản là “bao nhiêu mock đã được verify”.

Nếu nhóm chỉ nhìn số lượng test hoặc line coverage, có thể bỏ qua lỗ hổng **giữa những thành phần mà mỗi test đã thay bằng mock**.

## 3. Phân biệt độ cô lập và độ tin cậy

**Isolation (cô lập)**: test thay dependency bằng double để kiểm soát dữ liệu và loại bỏ I/O ngoài ý muốn.

**Fidelity (độ sát hệ thống thật)**: môi trường thử nghiệm thể hiện đúng một phần hành vi của hệ thống production.

Hai yếu tố thường có đánh đổi:

| Kiểu kiểm thử | Cô lập | Độ sát với hệ thống ngoài | Tốc độ thường thấy | Câu hỏi chính |
| --- | --- | --- | --- | --- |
| Unit với Mockito | Cao | Thấp ở phần đã mock | Nhanh | SUT quyết định đúng khi có response/exception giả lập? |
| Unit với stub/fake tự viết | Cao | Vừa ở quy tắc fake được mô hình hóa | Nhanh | State đơn giản và bất biến của SUT đúng? |
| Adapter test với HTTP server local | Vừa | Cao hơn với HTTP/JSON do adapter thật xử lý | Thường nhanh | Client tạo request và đọc response theo contract giả lập đúng? |
| DB integration test với engine phù hợp | Thấp hơn | Cao hơn về SQL/transaction | Chậm hơn unit | Schema, mapping và constraint hoạt động thật? |
| Provider sandbox/contract | Phụ thuộc môi trường | Cao hơn về giao thức provider | Biến động | Giả định của bên tiêu thụ khớp provider không? |
| E2E qua ứng dụng triển khai | Thấp | Bao phủ nhiều thành phần cùng lúc | Chậm, dễ lỗi môi trường | Luồng quan trọng kết nối các hệ thống được không? |

Đừng xem bảng như bảng xếp hạng. Một suite tốt thường dùng **nhiều lớp kiểm thử có mục tiêu khác nhau**; không cần cho mọi input đi qua toàn bộ stack.

### 3.1. Giả định cần kiểm tra là một phần của chất lượng test

Cách viết thiếu thông tin:

> Đã có unit test cho dịch vụ thuế nên đã xong.

Cách viết chính xác hơn:

> Unit test đã bao phủ tính tổng và xử lý rate không hợp lệ qua `TaxRatePort` mock. Còn thiếu test cho HTTP adapter về URL, header, JSON và status; hợp đồng rate cần được đối chiếu với provider thật.

Một câu mô tả **được gì / chưa được gì** giúp chọn việc kiểm thử bổ sung hiệu quả hơn tăng một số lượng `verify` không có mục đích.

## 4. Mẫu suy nghĩ: ranh giới thay thế chính là vùng cần xem xét

Trong hệ thống thật:

~~~mermaid
flowchart LR
    UI["Caller"] --> S["TaxBillService"]
    S --> PORT["TaxRatePort"]
    PORT --> AD["HttpTaxRateAdapter"]
    AD --> HTTP["HTTP client"]
    HTTP --> P["Tax provider API"]
    S --> STORE["OrderRepository"]
    STORE --> DB["Database"]
~~~

Unit test mock `TaxRatePort` cắt đi:

~~~mermaid
flowchart LR
    T["JUnit"] --> S["TaxBillService thật"]
    S --> M["Mockito TaxRatePort"]
    M --> R["Rate 0.10 / exception do test định nghĩa"]
~~~

Vì vậy các lỗi **bên phải port** (HTTP path, auth, provider JSON, timeout, mapping) không thể bị test này phát hiện. Test không hề thực thi code adapter.

### 4.1. Xác định điểm cắt của mỗi double

Mỗi khi gặp:

~~~java
@Mock TaxRatePort rates;
@Mock OrderRepository orders;
@Mock EventPublisher events;
~~~

hãy đặt ba câu hỏi:

1. **Double đang thay thế code thật nào?** Chỉ interface, hay cả adapter + network + persistence?
2. **Hợp đồng nào được giả định là đúng?** Shape, status, nullability, ordering, transaction, retry, timeout?
3. **Bằng chứng nào kiểm tra phần bị cắt?** Adapter test, DB integration, contract test, provider sandbox hay E2E?

Việc làm rõ ba câu hỏi khiến mock trở thành công cụ có chủ đích, không phải vùng mù vô tình.

## 5. Bản đồ rủi ro: mock có thể che khuất những gì?

| Ranh giới | Lỗi mà mock dễ bỏ qua | Test bổ sung phù hợp |
| --- | --- | --- |
| HTTP route & verb | Sai `/rates/VN`, nhầm POST/GET | Adapter test dùng HTTP server loopback |
| Header/auth | Thiếu `Authorization`, `Accept`, content type | Adapter test + provider contract/sandbox nếu có |
| JSON schema | Sai tên field, kiểu dữ liệu, null, field mới | Adapter/consumer-driven contract test |
| HTTP status | Không xử lý `400`, `401`, `429`, `500` hoặc body rỗng | Adapter test theo trạng thái |
| Timeout/retry | Treo vô hạn, retry sai chính sách, trùng side effect | Controlled clock/scheduler, fake server, integration |
| DB/ORM | Sai column, null constraint, query, ID, optimistic lock | Integration với DB engine phù hợp |
| Transaction | `save` được gọi nhưng rollback/commit không đúng | Integration test transaction |
| Broker/outbox | `publish` được gọi nhưng event không đến hoặc sai payload | Broker/adapter integration, outbox test |
| Concurrency | Lost update, double charge, race | Concurrency test + unique constraint/idempotency test |
| Configuration | Sai URL, secret injection, profile, TLS | Smoke/config test trên môi trường đại diện |
| Time/currency | Time zone/DST, decimal scale, rounding | Unit với Clock; boundary/property tests; integration cần thiết |
| Cache/state | Fake Map quá đơn giản, stale dữ liệu, TTL khác thật | Component/integration test với cache thật |
| Security boundary | Tenant ID khác, thiếu auth, trust input ngoài | Unit chính sách + integration security theo layer |

Không phải dự án nào cũng có tất cả rủi ro. Lập danh sách từ **các dependency đang được mock thực sự** và ưu tiên theo hậu quả.

### 5.1. Tập trung vào failure mode, không vào “độ đầy đủ của tool”

Sai mục tiêu: “Phải có đủ Mockito, Testcontainers, Pact, Selenium, JMeter”.

Mục tiêu phù hợp: “Khi provider trả `429`, adapter và service có hành vi nào? Có thể trả kết quả sai hoặc gửi lại giao dịch gây trùng không? Test hiện tại đã tạo được tình huống đó chưa?”

Sau khi mô tả failure mode, mới chọn loại test và thư viện.

## 6. Xếp hạng khoảng trống dựa trên rủi ro

Một cách đánh giá đơn giản:

- **Impact (I)**: nếu lỗi lọt production, mức thiệt hại từ 1 đến 5.
- **Likelihood (L)**: mức dễ xảy ra dựa trên độ phức tạp và lịch sử lỗi, từ 1 đến 5.
- **Detection gap (D)**: mức thiếu bằng chứng kiểm thử hiện có, từ 1 đến 5.

Tính điểm tham khảo:

\[
R = I \times L \times D
\]

Đây là **thang ưu tiên nội bộ mang tính định tính**, không phải xác suất lỗi hoặc chuẩn ISO bắt buộc. Nhóm phải xác định ý nghĩa từng mức trước khi sử dụng.

Ví dụ minh họa:

| Khoảng trống | I | L | D | R | Hướng bổ sung |
| --- | ---: | ---: | ---: | ---: | --- |
| Provider JSON đổi tên field `rate` | 4 | 4 | 5 | 80 | Adapter + provider contract |
| Tính tổng sai ở mốc làm tròn | 4 | 3 | 2 | 24 | Unit boundary/property |
| Sai header xác thực | 5 | 3 | 4 | 60 | Adapter + sandbox smoke |
| Ghi đơn lặp khi hai request cùng ID | 5 | 4 | 5 | 100 | DB unique/idempotency + concurrency |
| Một formatter thuần hiển thị sai dấu cách | 1 | 2 | 2 | 4 | Unit nhỏ |

Không cần phải viết E2E cho mọi trường hợp. Hãy ưu tiên những lỗ hổng **tác động cao, dễ xảy ra, chưa có test bảo vệ**.

### 6.1. Quy tắc quyết định “đủ” cho một khoảng trống

Một rủi ro được coi là có bằng chứng chấp nhận được khi:

1. Có **hợp đồng rõ** (ví dụ `GET /api/rates/VN` trả JSON với `rate` dạng chuỗi thập phân).
2. Có **test đặt đúng ở lớp có thể kiểm chứng hợp đồng**.
3. Có assertion phát hiện lỗi cụ thể (không chỉ “không ném exception”).
4. Có cách tái hiện bằng môi trường kiểm thử ổn định.
5. Có người chịu trách nhiệm cập nhật test khi hợp đồng ngoài thay đổi.

Nếu chưa có bằng chứng, ghi nhận **residual risk**, không tuyên bố “đã cover” chỉ nhờ mock.

## 7. Bài toán xuyên suốt: tính thuế từ cổng HTTP

Ta dùng ví dụ Java 17 với một `TaxBillService` (SUT thật) và một `TaxRatePort` (cổng lấy tỷ lệ thuế).

Quy tắc minh họa:

1. `country` phải là đúng hai ký tự Latin uppercase như `VN`, `US` (demo, không thay bộ kiểm tra ISO country code đầy đủ).
2. `subtotal` không được null hoặc âm, chỉ chấp nhận độ chính xác đến hai chữ số thập phân.
3. `TaxRatePort.rateFor(country)` trả `BigDecimal` trong khoảng `0` đến `1`, ví dụ `0.10` nghĩa là 10%.
4. Thuế được tính bằng `subtotal × rate` và làm tròn hai chữ số theo `RoundingMode.HALF_UP`.
5. Tổng = subtotal sau chuẩn hóa scale 2 + tax.
6. Nếu rate null hoặc ngoài khoảng, service ném `IllegalStateException`.
7. Lỗi provider từ adapter được truyền lên; service không âm thầm biến lỗi thành thuế suất 0.

**Đây là chính sách của ví dụ**, không khẳng định mọi loại thuế trong thực tế được tính như vậy. Ứng dụng cần xác định country/region, miễn giảm, tiền tệ và rounding theo nghiệp vụ thật.

### 7.1. Hai lớp kiểm thử cần kết hợp

**Lớp A — Unit test cho TaxBillService**

Dùng Mockito `TaxRatePort`: nhanh, xác định, bao phủ validation, rounding, rate bất thường và lỗi được truyền qua.

**Lớp B — Adapter test cho HttpTaxRateAdapter**

Dùng **`HttpClient` thật** và **`HttpServer` loopback** của JDK làm endpoint kiểm soát được: kiểm tra URL, HTTP GET, header, response status, JSON field, kiểu dữ liệu, timeout/các lỗi phù hợp.

Lớp B không thay thế kết nối tới provider thật; nó chứng minh **adapter thực xử lý đúng hợp đồng mà test server mô phỏng**. Hợp đồng ấy phải được đối chiếu với tài liệu/chứng cứ của provider.

## 8. Mã Java 17: SUT thật và port nhỏ

Tạo `src/main/java/com/example/tax/TaxBillService.java`:

~~~java
package com.example.tax;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class TaxBillService {
    private final TaxRatePort rates;

    public TaxBillService(TaxRatePort rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    public TaxBill calculate(
            String country,
            BigDecimal subtotal) {

        if (country == null
                || !country.matches("[A-Z]{2}")
                || subtotal == null
                || subtotal.signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid tax bill request");
        }

        final BigDecimal money;
        try {
            // Không âm thầm làm tròn subtotal được truyền vào.
            money = subtotal.setScale(
                    2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException invalidPrecision) {
            throw new IllegalArgumentException(
                    "Subtotal has more than 2 decimal places",
                    invalidPrecision);
        }

        BigDecimal rate = rates.rateFor(country);

        if (rate == null
                || rate.signum() < 0
                || rate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalStateException(
                    "Invalid provider tax rate");
        }

        BigDecimal tax = money.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        return new TaxBill(
                country,
                money,
                tax,
                money.add(tax));
    }
}

interface TaxRatePort {
    BigDecimal rateFor(String country);
}

record TaxBill(
        String country,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total) {}
~~~

Một public class và các kiểu top-level package-private cùng file biên dịch được với Java 17. Trong production có thể tách file theo package và thêm domain validation thích hợp.

### 8.1. Điều gì được kiểm tra ở lớp service?

- Reject country/subtotal sai trước khi gọi dependency.
- Không dùng `double` cho phép tính tiền.
- Kiểm tra rate null, âm, lớn hơn 100%.
- Làm tròn thuế tại một thời điểm có chủ đích.
- Không bỏ qua lỗi từ dependency.

Đó là **logic thuần và orchestration** mà unit test với Mockito làm tốt.

### 8.2. Điều gì KHÔNG được kiểm tra ở lớp service?

- HTTP adapter có gửi `GET` đúng route hay không.
- Provider thực có trả `{"rate":"0.10"}` hay không.
- Network có nhận body, đóng stream và xử lý timeout hay không.
- Config URI, TLS và header có chính xác không.

Vì những phần này **không chạy** khi `TaxRatePort` là Mockito mock.

### 8.3. Lưu ý về BigDecimal và dữ liệu tiền

`BigDecimal("10.05") × BigDecimal("0.10")` tạo `1.0050`; với `HALF_UP` về hai chữ số sẽ là `1.01`. Một test dùng số tròn `100.00` có thể không phát hiện lỗi rounding. Vì vậy unit test nên có **giá trị biên** chứ không chỉ happy path.

Không chuyển kết quả sang `double` để so sánh xấp xỉ nếu domain sử dụng decimal exact. Cũng cần nhớ `BigDecimal.equals` xét scale: ví dụ `0.1` và `0.10` có thể biểu diễn cùng số học nhưng không bằng nhau theo `equals`.

## 9. Cấu hình Gradle cho hai lớp kiểm thử

Ví dụ dùng Java 17, JUnit Jupiter, Mockito 5 và Jackson để parse JSON trong adapter thật. `build.gradle` theo Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.2'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Các version này **chỉ là bộ phiên bản cố định minh họa**, không khẳng định là phiên bản mới nhất hoặc phù hợp mọi dự án. Dự án thực cần kiểm tra dependency management và chính sách bảo mật/khả năng tương thích.

`com.sun.net.httpserver.HttpServer` được cung cấp bởi module `jdk.httpserver` của JDK, không phải một API ứng dụng Spring Boot hay server production. Nó đủ để tạo endpoint loopback nhỏ trong một test JDK 17 trên môi trường có module này. Khi chạy theo module path có cấu hình JPMS riêng, dự án có thể cần khai báo `requires jdk.httpserver` ở module test. Nếu JDK bị tối giản không gồm module, thay bằng một HTTP mock server library được dự án hỗ trợ.

Cấu trúc bài:

~~~text
src/
├── main/java/com/example/tax/
│   ├── TaxBillService.java
│   └── HttpTaxRateAdapter.java
└── test/java/com/example/tax/
    ├── TaxBillServiceTest.java
    └── HttpTaxRateAdapterTest.java
~~~

Chạy riêng hai lớp khi đã tạo dự án:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.tax.TaxBillServiceTest"
.\gradlew.bat test --tests "com.example.tax.HttpTaxRateAdapterTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.tax.TaxBillServiceTest'
./gradlew test --tests 'com.example.tax.HttpTaxRateAdapterTest'
~~~

Phần unit test không mở socket. Phần adapter test mở **cổng ngẫu nhiên chỉ trên loopback 127.0.0.1** và đóng server sau mỗi test; nó không gửi request tới provider hoặc Internet.

## 10. Bộ unit test: bảo vệ logic dù rate lấy từ mock

Tạo `src/test/java/com/example/tax/TaxBillServiceTest.java`:

~~~java
package com.example.tax;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TaxBillServiceTest {
    @Mock
    TaxRatePort rates;

    private TaxBillService service;

    @BeforeEach
    void setUp() {
        service = new TaxBillService(rates);
    }

    @Test
    void calculatesTaxWithKnownRate() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("100.00"));

        assertEquals(
                new TaxBill(
                        "VN",
                        new BigDecimal("100.00"),
                        new BigDecimal("10.00"),
                        new BigDecimal("110.00")),
                bill);

        verify(rates).rateFor("VN");
    }

    @Test
    void roundsHalfUpAtCentBoundary() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("10.05"));

        assertEquals(
                new BigDecimal("1.01"),
                bill.tax());

        assertEquals(
                new BigDecimal("11.06"),
                bill.total());
    }

    @Test
    void rejectsInvalidInputWithoutConsultingProvider() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "vn", new BigDecimal("10.00")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("-1.00")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("1.001")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        null, new BigDecimal("10.00")));

        verifyNoInteractions(rates);
    }

    @Test
    void rejectsMissingRate() {
        when(rates.rateFor("VN"))
                .thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));

        assertEquals(
                "Invalid provider tax rate",
                error.getMessage());

        verify(rates).rateFor("VN");
    }

    @Test
    void rejectsNegativeRate() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("-0.01"));

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }

    @Test
    void rejectsRateAboveOne() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("1.01"));

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }

    @Test
    void preservesProviderFailure() {
        RuntimeException failure =
                new IllegalStateException(
                        "Tax provider unavailable");

        when(rates.rateFor("VN"))
                .thenThrow(failure);

        RuntimeException observed = assertThrows(
                RuntimeException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));

        assertSame(failure, observed);
    }

    @Test
    void zeroSubtotalIsAllowed() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", BigDecimal.ZERO);

        assertEquals(
                new BigDecimal("0.00"),
                bill.tax());

        assertEquals(
                new BigDecimal("0.00"),
                bill.total());
    }
}
~~~

Bộ này có **tám unit test** với `TaxBillService` thật và một Mockito mock `TaxRatePort`. Test không cần mạng, không cần server và không phụ thuộc vào các trạng thái HTTP.

### 10.1. Những lỗi mà unit test này phát hiện tốt

| Lỗi đưa vào SUT | Test liên quan |
| --- | --- |
| Không validate country | `rejectsInvalidInputWithoutConsultingProvider` |
| Dùng `RoundingMode.DOWN` thay `HALF_UP` | `roundsHalfUpAtCentBoundary` |
| Không kiểm tra rate null | `rejectsMissingRate` |
| Chấp nhận thuế suất âm | `rejectsNegativeRate` |
| Chấp nhận rate cao hơn 100% | `rejectsRateAboveOne` |
| Âm thầm đổi lỗi provider thành zero tax | `preservesProviderFailure` |
| Truy cập provider cho input sai | `verifyNoInteractions(rates)` |
| Tính sai tổng thuế | `calculatesTaxWithKnownRate` |

### 10.2. Vì sao không cần verifyNoMoreInteractions cho mọi test?

Mỗi test đã assert kết quả/exception, và một số test xác nhận ranh giới bắt buộc bằng `verify`. Không cần khóa tất cả implementation details chỉ để làm test trông “nghiêm”. Nếu service thay cách logging hoặc cache nhưng hợp đồng vẫn đúng, bộ test không nên vỡ vô cớ.

### 10.3. Unused stubbing không phải cách tăng coverage

Test `rejectsInvalidInputWithoutConsultingProvider` không cần `when`. Đặt stub chung trong `@BeforeEach` có thể gây `UnnecessaryStubbingException` ở Mockito strict stubbing. Giữ fixture tối giản giúp tránh việc kiểm thử bắt đầu phụ thuộc một mock response vô nghĩa.

### 10.4. Những lỗi mà unit test này KHÔNG thể phát hiện

Hãy cố tình sửa adapter production, ví dụ đổi `"/rates/VN"` thành `"/rate/VN"` hoặc JSON field `"rate"` thành `"tax_rate"`. **Tám unit test này vẫn có thể xanh** vì không chạy adapter.

Đó chính là khoảng trống cần loại kiểm thử bổ sung, không phải dấu hiệu unit test đã vô ích.

## 11. Mã adapter HTTP thật để thấy phần đang bị mock che

Tạo `src/main/java/com/example/tax/HttpTaxRateAdapter.java`:

~~~java
package com.example.tax;

import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class HttpTaxRateAdapter implements TaxRatePort {
    private final URI baseUri;
    private final HttpClient client;
    private final ObjectMapper mapper;

    public HttpTaxRateAdapter(
            URI baseUri,
            HttpClient client,
            ObjectMapper mapper) {

        this.baseUri = Objects.requireNonNull(baseUri);
        this.client = Objects.requireNonNull(client);
        this.mapper = Objects.requireNonNull(mapper);

        String scheme = baseUri.getScheme();

        if (baseUri.getHost() == null
                || !("http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme))
                || !baseUri.toString().endsWith("/")) {
            throw new IllegalArgumentException(
                    "Base URI must be absolute HTTP(S) with trailing slash");
        }
    }

    @Override
    public BigDecimal rateFor(String country) {
        if (country == null
                || !country.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "Invalid country code");
        }

        URI endpoint =
                baseUri.resolve("rates/" + country);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response =
                    client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            if (response.statusCode() != 200) {
                throw new RateLookupException(
                        "Upstream HTTP " + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("");

            if (!contentType.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new RateLookupException(
                        "Unexpected content type");
            }

            JsonNode document = mapper.readTree(
                    response.body());

            if (document == null
                    || !document.isObject()
                    || !document.has("rate")
                    || !document.get("rate").isTextual()) {
                throw new RateLookupException(
                        "Missing textual rate");
            }

            try {
                return new BigDecimal(
                        document.get("rate").asText());
            } catch (NumberFormatException invalidDecimal) {
                throw new RateLookupException(
                        "Invalid decimal rate",
                        invalidDecimal);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RateLookupException(
                    "Interrupted while calling provider",
                    interrupted);
        } catch (IOException transportOrJsonError) {
            throw new RateLookupException(
                    "Transport or JSON parsing failure",
                    transportOrJsonError);
        }
    }
}

final class RateLookupException extends RuntimeException {
    RateLookupException(String message) {
        super(message);
    }

    RateLookupException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Đây là code adapter **thật** với JDK `HttpClient` và Jackson `ObjectMapper`. Nó không phải Mockito mock. Nó tạo HTTP request, kiểm tra status/Content-Type và parse JSON theo contract đã chọn:

~~~json
{"rate":"0.10"}
~~~

Contract mô phỏng này cố ý dùng **chuỗi thập phân** để tránh nhập nhằng về biểu diễn số. Nếu provider thật trả number JSON thay vì string, adapter sẽ từ chối — chính vì vậy cần đối chiếu contract với provider chứ không tự đặt giả định.

### 11.1. Những giả định đáng đưa vào test

1. Base URI có dấu `/` cuối; `resolve("rates/VN")` cho route đúng.
2. Giao thức là HTTP(S), không phải một URI tương đối hoặc file local.
3. `GET`, không phải `POST`.
4. Header `Accept: application/json`.
5. Status thành công chỉ là `200` theo hợp đồng mô phỏng.
6. Body có object JSON với field `rate` dạng string.
7. `rate` chuyển được sang `BigDecimal`.
8. JSON không hợp lệ hoặc transport lỗi phải thành `RateLookupException`.
9. `InterruptedException` phải phục hồi interrupt flag.
10. Adapter không tự biến HTTP lỗi thành `BigDecimal.ZERO`.

Nếu một giả định sai trong provider thật, mọi unit test dùng `when(rateFor(...))` đều có thể vẫn xanh. Adapter test giúp phát hiện nhiều sai khác trong **implementation adapter**, còn provider contract/sandbox là bằng chứng về **giả định bên ngoài**.

### 11.2. Vì sao đặt timeout ở request?

~~~java
.timeout(Duration.ofSeconds(2))
~~~

là **thời hạn theo một request HTTP**, không phải retry policy. Test không chứng minh timeout sẽ luôn chính xác tuyệt đối dưới mọi scheduler, và ví dụ không tự thực hiện retry. Nếu sản phẩm yêu cầu retry, cần quyết định rõ error nào retryable, backoff, tổng deadline và idempotency.

### 11.3. Không ghi nguyên body hoặc credential vào exception

Thông báo lỗi adapter chỉ ghi loại lỗi và HTTP status, không in body. Provider response có thể chứa dữ liệu nhạy cảm, chi tiết nội bộ hoặc token. Với lỗi HTTP thực, hệ thống logging/observability phải có chính sách redaction phù hợp.

## 12. Adapter integration test với HTTP server loopback

Tạo `src/test/java/com/example/tax/HttpTaxRateAdapterTest.java`:

~~~java
package com.example.tax;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HttpTaxRateAdapterTest {
    private HttpServer server;
    private HttpTaxRateAdapter adapter;

    private final AtomicInteger replyStatus =
            new AtomicInteger(200);

    private final AtomicReference<String> replyBody =
            new AtomicReference<>("{\"rate\":\"0.10\"}");

    private final AtomicReference<String> replyContentType =
            new AtomicReference<>("application/json");

    private final AtomicReference<String> observedPath =
            new AtomicReference<>();

    private final AtomicReference<String> observedMethod =
            new AtomicReference<>();

    private final AtomicReference<String> observedAccept =
            new AtomicReference<>();

    @BeforeEach
    void startLocalServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/api/rates/", exchange -> {
            observedPath.set(
                    exchange.getRequestURI().getRawPath());
            observedMethod.set(exchange.getRequestMethod());
            observedAccept.set(
                    exchange.getRequestHeaders()
                            .getFirst("Accept"));

            byte[] bytes = replyBody.get()
                    .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", replyContentType.get());

            exchange.sendResponseHeaders(
                    replyStatus.get(), bytes.length);

            try (OutputStream output =
                         exchange.getResponseBody()) {
                output.write(bytes);
            }
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:"
                        + server.getAddress().getPort()
                        + "/api/");

        adapter = new HttpTaxRateAdapter(
                base,
                HttpClient.newHttpClient(),
                new ObjectMapper());
    }

    @AfterEach
    void stopLocalServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void constructsRealGetRequestAndParsesRate()
            throws Exception {

        BigDecimal rate = adapter.rateFor("VN");

        assertEquals(
                new BigDecimal("0.10"),
                rate);

        assertEquals("GET", observedMethod.get());
        assertEquals(
                "/api/rates/VN", observedPath.get());

        assertEquals(
                "application/json", observedAccept.get());
    }

    @Test
    void serviceCanUseRealAdapterWithLocalProvider() {
        TaxBillService service =
                new TaxBillService(adapter);

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("100.00"));

        assertEquals(
                new BigDecimal("110.00"),
                bill.total());

        assertEquals(
                "/api/rates/VN", observedPath.get());
    }

    @Test
    void nonSuccessHttpStatusIsNotTreatedAsZeroTax() {
        replyStatus.set(503);
        replyBody.set("{\"error\":\"unavailable\"}");

        RateLookupException error = assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));

        assertTrue(error.getMessage().contains("503"));
    }

    @Test
    void missingJsonFieldIsRejected() {
        replyBody.set("{\"tax_rate\":\"0.10\"}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void jsonNumberIsRejectedByTextualRateContract() {
        replyBody.set("{\"rate\":0.10}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void invalidDecimalStringIsRejected() {
        replyBody.set("{\"rate\":\"oops\"}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void invalidJsonIsRejected() {
        replyBody.set("{not-valid-json}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void wrongContentTypeIsRejected() {
        replyContentType.set("text/plain");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void serviceStillRejectsOutOfRangeProviderValue() {
        replyBody.set("{\"rate\":\"1.40\"}");

        TaxBillService service =
                new TaxBillService(adapter);

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }
}
~~~

Bộ test này có **chín kịch bản**, chạy **adapter thật**, gọi server loopback ở một cổng được hệ điều hành cấp tự động bằng `0`. Các test không cần Internet và không chạm provider production.

### 12.1. Tại sao dùng cổng 0?

~~~java
new InetSocketAddress("127.0.0.1", 0)
~~~

yêu cầu hệ điều hành cấp một cổng trống để giảm xung đột giữa các lần chạy test. Tránh hard-code `8080` vì CI hoặc máy dev có thể đang dùng cổng đó.

Server chỉ bind vào loopback, không mở cổng mạng công khai. `@AfterEach` dừng server sau mỗi test, tránh rò tài nguyên.

### 12.2. Vì sao dùng AtomicReference trong server fixture?

HTTP server xử lý request trên thread mà JDK server quản lý. `AtomicReference` và `AtomicInteger` cho phép test đặt phản hồi rồi quan sát đường gọi với tính hiển thị giữa các thread. Mỗi test instance có fixture riêng theo JUnit Jupiter mặc định.

**AtomicReference không đồng nghĩa test tự điều khiển mọi lịch chạy.** Với các tình huống race phức tạp cần latch/future hoặc executor kiểm soát được, chứ không chỉ dùng biến atomic.

### 12.3. Ghi lại request thật, không tự đoán adapter đã gửi gì

Trong handler:

~~~java
observedPath.set(
        exchange.getRequestURI().getRawPath());

observedMethod.set(exchange.getRequestMethod());

observedAccept.set(
        exchange.getRequestHeaders().getFirst("Accept"));
~~~

Sau lời gọi `adapter.rateFor("VN")` hoàn tất, test assert `GET`, route và header. Nếu developer sửa adapter thành `GET /api/rate/VN`, server không có context khớp và test sẽ không còn nhận response thành công.

Đây là lớp bằng chứng **không tồn tại trong unit test đã mock TaxRatePort**.

### 12.4. Bộ test adapter vẫn có lỗ hổng

Test server trả `{"rate":"0.10"}` do **chính nhóm phát triển chọn**. Nếu provider thực tế trả `{"tax_rate":0.10}`, bộ adapter test cũng có thể xanh vì hai phía trong test cùng giả định sai.

Do đó:

- **Local adapter test** chứng minh code client tuân theo **mô hình giao thức được viết trong test**.
- **Provider contract/sandbox test** cần xác nhận mô hình đó **phù hợp với provider thật**.
- **Production observability** mới cho biết phản hồi thực tế, latency và lỗi vận hành khi hệ thống hoạt động.

Không gọi một HTTP mock server là bằng chứng “đã tích hợp thành công với provider thật”.

## 13. Contract test: kiểm tra giả định của chính mock

Một consumer (ứng dụng của bạn) và một provider (dịch vụ ngoài) có hai cách hiểu khác nhau về giao thức, dù cả hai test đơn vị đều xanh.

Ví dụ consumer giả định:

~~~json
{
  "rate": "0.10"
}
~~~

Nhưng provider thực tế có thể định nghĩa:

~~~json
{
  "taxRate": 0.10,
  "country": "VN"
}
~~~

Nếu test server trong mục 12 do team consumer tự viết theo giả định sai, **adapter test vẫn xanh**. Điều còn thiếu không phải một dòng `verify`, mà là **xác thực hợp đồng ở nguồn đáng tin**.

Các nguồn bằng chứng có thể là:

- OpenAPI/JSON Schema được provider duy trì và phát hành theo phiên bản.
- Consumer-driven contract được provider thực thi xác nhận.
- Sandbox/provider test environment được quyền truy cập có kiểm soát.
- Một tập mẫu response chuẩn do provider sở hữu.
- Integration smoke test theo lịch, có quản lý dữ liệu và secret, không được phép gây giao dịch thật ngoài ý muốn.

### 13.1. Consumer-driven contract kiểm tra điều gì?

Consumer mô tả một interaction thật sự mình cần:

~~~text
GET /api/rates/VN
Accept: application/json

Expected provider response:
HTTP 200
Content-Type: application/json
Body: {"rate":"0.10"}
~~~

Provider thực thi/verify contract này trên chính implementation của họ. Nếu provider thay field `rate` thành `taxRate` mà không duy trì tương thích, contract verification sẽ báo sai khác **trước khi consumer production gọi thật**, nếu quy trình release chạy đầy đủ.

**Lưu ý:** một bản contract chỉ do consumer sinh ra rồi lưu trên máy consumer chưa chứng minh provider chấp nhận nó. Bước quan trọng là **provider-side verification hoặc bằng chứng từ endpoint thật**.

### 13.2. Không tự nhận một JSON field là hợp đồng

Trong ví dụ, field `rate` dạng string là lựa chọn minh họa. Trước khi dùng ở một dự án thật, phải có tài liệu/quy định rõ:

- Path và phương thức HTTP.
- Tên field, kiểu field, nullability và khả năng có thêm field.
- Đơn vị: `0.10` = 10%, hay `10` = 10%?
- Thuế suất áp dụng theo quốc gia, khu vực hoặc mã sản phẩm?
- Versioning, backward compatibility.
- Những status code và error body được cam kết.
- Authentication, rate limiting, retry, timeout.
- Giới hạn precision và range của số thập phân.

Mock mạnh nhất khi nó được dựng từ **hợp đồng có bằng chứng**, không phải từ những gì team hy vọng provider sẽ trả.

### 13.3. Khi contract không thể chạy trong CI nội bộ

Nếu provider ngoài không hỗ trợ contract verification:

1. Duy trì adapter test cục bộ để ngăn lỗi implementation.
2. Dùng sandbox có quyền và dữ liệu an toàn nếu khả thi.
3. Quản lý version/nguồn của sample response.
4. Có smoke check được tổ chức riêng, không gọi production endpoint tùy tiện từ mọi unit test.
5. Ghi nhận residual risk và theo dõi provider changelog/incident khi thích hợp.

Đừng tự động biến mọi test thành network test flakey; một lớp smoke riêng có thể cung cấp bằng chứng bổ sung mà vẫn giữ suite unit nhanh.

## 14. Database: verify(save) không chứng minh persistence

Giả sử service ghi một bản ghi đơn hàng:

~~~java
orders.save(order);

verify(orders).save(order);
~~~

Mockito xác nhận method được gọi trên mock. Nó không kiểm tra:

- Mã Java entity có map đúng column name không.
- Schema migration đã chạy chưa.
- Database có cột `NOT NULL` phù hợp không.
- Unique index có chặn hai đơn cùng ID không.
- Transaction có commit/rollback đúng phạm vi không.
- Query truy xuất trả đúng dữ liệu sau khi connection khác đọc không.
- Lock/version field có ngăn lost update không.

### 14.1. Chọn test trên database engine phù hợp

Nếu production dùng PostgreSQL, một integration test quan trọng nên thực thi với PostgreSQL hoặc môi trường bảo đảm hành vi tương đương cho tính năng cần kiểm tra. Thay bằng in-memory fake `HashMap` hoặc H2 có thể không phản ánh cùng:

- SQL dialect.
- Constraint behavior.
- Transaction isolation.
- JSON/array/column type.
- Locking/concurrency.
- Default values, timezone conversion.

Testcontainers có thể hỗ trợ khởi tạo database trong container và dọn tài nguyên theo test suite, **nếu hạ tầng CI cho phép**. Đây là một công cụ để chạy integration test; không cần thêm nó vào mọi unit test. Khi hệ thống không hỗ trợ container, có thể dùng database thử nghiệm quản lý riêng với cơ chế reset dữ liệu chặt chẽ.

### 14.2. Một kiểm tra persistence đáng tin

Với một `OrderRepositoryAdapter` thực:

1. Chạy schema/migrations cần thiết trên DB test.
2. Tạo một order hợp lệ.
3. Dùng adapter thật lưu trong transaction.
4. Commit.
5. Dùng một connection/transaction khác đọc lại.
6. Assert toàn bộ field quan trọng.
7. Thử duplicate key và assert constraint chặn đúng.
8. Kiểm tra rollback khi một thao tác trong transaction lỗi.
9. Dọn dữ liệu test hoặc rollback theo chính sách fixture.

Một assertion hữu ích là **đọc lại từ hệ thống thật sau commit**, không chỉ `verify(repository).save(...)`.

### 14.3. Test transaction ở cấp nào?

Nếu business service có quy tắc “ghi đơn và outbox event trong **cùng transaction**”, cần test với transaction manager/database thật ở lớp tích hợp. Unit test có thể xác minh service đã **yêu cầu** hai thao tác, nhưng không thể chứng minh chúng **commit hoặc rollback nguyên tử**.

Ví dụ invariant cần test:

~~~text
Nếu order transaction rollback
=> không được có outbox event đã commit độc lập.

Nếu order đã commit
=> outbox record tương ứng phải được ghi bền vững.
~~~

Trong nhiều thiết kế, broker publish được thực hiện **sau** commit qua outbox relay; unit mock publish không kiểm tra đầy đủ consistency giữa DB và broker.

## 15. Fake repository: hữu ích nhưng có thể che khác biệt persistence

Một fake nhỏ:

~~~java
final class InMemoryOrders {
    private final Map<String, Order> rows =
            new HashMap<>();

    void save(Order order) {
        rows.put(order.id(), order);
    }

    Order find(String id) {
        return rows.get(id);
    }
}
~~~

giúp unit test nhiều bước nhanh, nhưng có thể vô tình:

- **Ghi đè** một order trùng ID thay vì ném lỗi unique constraint.
- Trả đúng **cùng object mutable** đã lưu, khác semantic của DB load.
- Không kiểm tra nullable column.
- Không mô phỏng transaction rollback.
- Không mô phỏng concurrent update.
- Không mô phỏng serialization/precision.

Vì vậy:

- Dùng fake cho logic trạng thái rõ ràng, nhỏ, có vòng đời test độc lập.
- Nếu behavior của fake là một hợp đồng được dựa vào, cũng nên có test kiểm chứng fake hoạt động theo ý định.
- Không dùng fake như chứng cứ duy nhất cho đặc tính mà DB thật mới quyết định.
- Với domain có concurrency/idempotency, để database adapter và constraint nhận trách nhiệm được test tại tầng integration.

### 15.1. Một anti-pattern về tính trùng lặp

~~~java
// Fake overwrites silently:
rows.put(order.id(), order);
~~~

Nếu production cần uniqueness, dòng này đang **che lỗi**. Fake nên được viết rõ mục tiêu; nếu mục tiêu là mô phỏng uniqueness, `putIfAbsent` và ném exception có thể phù hợp. Nhưng test với fake vẫn chưa chứng minh unique index production tồn tại.

## 16. Concurrency và idempotency: mock không kiểm tra tranh chấp thời gian

Giả sử hai request đồng thời cùng order ID:

~~~text
Thread A: findById("ORD-7") -> empty
Thread B: findById("ORD-7") -> empty
Thread A: charge("ORD-7", 100)
Thread B: charge("ORD-7", 100)
Thread A: save(receipt)
Thread B: save(receipt)
~~~

Một unit test **tuần tự** gọi service hai lần có thể xanh:

- Lần 1 thấy chưa có receipt, charge và save.
- Lần 2 thấy receipt, trả kết quả cũ.

Nhưng nó **không chứng minh** hai request đồng thời được xử lý duy nhất một lần. Mock repository với `thenReturn(empty, present)` còn dễ làm lịch sự kiện “đẹp” hơn thực tế.

### 16.1. Tách ba cấp bảo đảm

**Cấp 1 — Logic unit:** service có kiểm tra request ID và nhận biết receipt đã có không?

**Cấp 2 — Đồng bộ/điều phối cục bộ:** khi hai worker cùng xử lý, lock/queue/state machine bảo vệ điều gì?

**Cấp 3 — Bảo đảm durable/distributed:** sau restart hoặc ở nhiều instance, unique constraint, idempotency key, payment provider và DB transaction có ngăn tác động trùng không?

Một `synchronized` block hoặc `AtomicBoolean` trên JVM có thể bảo vệ một số race cục bộ; nó không tạo exactly-once delivery qua nhiều process.

### 16.2. Test bổ sung phù hợp

- **Unit test**: các nhánh đã tồn tại/chưa tồn tại; retry path theo kịch bản.
- **Concurrency test**: dùng `CountDownLatch`/barrier để buộc hai worker đi qua cùng điểm tranh chấp, không dùng `Thread.sleep`.
- **DB integration**: kiểm chứng unique constraint, optimistic locking và transaction.
- **Provider contract/integration**: xác minh idempotency key được gửi đúng và provider xử lý yêu cầu lặp theo hợp đồng.

Không dùng một test concurrency với mock repository để tuyên bố hệ thống phân tán đã exactly-once. Đặc tính cuối cùng nằm ở tổ hợp nhiều tầng.

### 16.3. Khi nào verifier(times(1)) là đúng?

~~~java
verify(payments, times(1)).charge(orderId, amount);
~~~

có ý nghĩa để bảo vệ **một invocation trên một SUT/mock** trong một kịch bản được kiểm soát. Nó không bảo vệ nhiều instance production, retry từ network, crash sau charge trước save hoặc callback báo lặp.

Đúng là dùng `times(1)` cho hợp đồng **local orchestration**; sai là diễn giải nó như một bảo đảm toàn hệ thống.

## 17. Timeout, retry và điều kiện mạng

Một unit test:

~~~java
when(rates.rateFor("VN"))
        .thenThrow(new RateLookupException(
                "Provider unavailable"));
~~~

kiểm tra **cách SUT phản ứng khi port ném lỗi**. Nó không tự thực hiện:

- TCP connection timeout.
- DNS failure.
- HTTP 429/503.
- Read timeout.
- Socket đóng giữa response.
- Retry/backoff bằng một scheduler thật.
- Cancellation khi caller đã hết deadline.

### 17.1. Viết chính sách retry trước khi viết test

Các câu hỏi quan trọng:

1. Status nào retryable? `429`, `503` hay một tập riêng do provider quy định?
2. Request có idempotent không? Tra thuế có thể retry an toàn hơn charge payment.
3. Tối đa bao nhiêu lần thử?
4. Tổng deadline tính từ đâu?
5. Có dùng `Retry-After` theo đúng provider contract không?
6. Chờ giữa lần thử bằng scheduler được inject hay `Thread.sleep`?
7. Khi timeout sau khi server đã nhận request, kết quả là thất bại hay **chưa biết**?

Nếu không trả lời, mock `thenThrow(...).thenReturn(...)` có thể chứng minh service chuyển trạng thái theo một chuỗi giả định **khác chính sách production**.

### 17.2. Khi cần test retry ở unit

Ví dụ với một `RetryingTaxRatePort` bao quanh `TaxRatePort`, có thể cấu hình:

~~~java
when(delegate.rateFor("VN"))
        .thenThrow(new RateLookupException("temporary"))
        .thenReturn(new BigDecimal("0.10"));
~~~

Sau đó chạy **implementation retry thật**, assert rate cuối cùng và số lần gọi phù hợp contract. Nếu cần kiểm tra backoff, inject một `Sleeper`/scheduler fake để không ngủ thật.

Đây là đoạn ý tưởng cho một wrapper retry **chưa triển khai trong mã chính của bài**; không hiểu rằng `TaxBillService` mẫu ở mục 8 tự có retry. Không cần thêm `Thread.sleep` vào unit test để “chờ retry”.

### 17.3. Adapter test HTTP status chưa tự kiểm tra retry

Test loopback trong mục 12 xác minh adapter **ném lỗi** cho HTTP 503. Nó chưa kiểm tra retry vì code adapter mẫu **không có retry**. Đây là một ví dụ về cách viết đúng phạm vi bao phủ: không tuyên bố test đã xác minh tính năng mà production code không có.

## 18. Hợp đồng sự kiện và hệ thống message broker

Một service phát event:

~~~java
publisher.publish(new OrderCreated(orderId));
verify(publisher).publish(expected);
~~~

có thể vẫn không tương tác được với consumer thật nếu:

- Topic/exchange name sai.
- Serializer/schema sai version.
- Header routing/tenant sai.
- Consumer yêu cầu một field chưa có.
- Publish xảy ra trước transaction commit.
- Acknowledgement, retry hoặc dead-letter behavior khác giả định.
- Event trùng lặp hoặc mất thứ tự so với yêu cầu.

Test bổ sung:

- **Unit** kiểm tra event payload/điều kiện phát.
- **Serializer/contract test** kiểm tra schema event, backward compatibility và consumer expectations.
- **Broker integration** kiểm tra publish/read thực với broker test và cấu hình phù hợp.
- **Outbox integration** kiểm tra order + outbox commit đúng.
- **E2E** kiểm tra một luồng quan trọng đi qua các thành phần nếu lợi ích lớn hơn chi phí.

Không phải test nào cũng cần broker thật; chỉ những rủi ro liên quan broker/serialization/commit mới đòi bằng chứng đó.

## 19. Kiểm tra biến đổi dữ liệu và security boundary

Mockito matcher `any()` có thể làm một lỗi nghiêm trọng biến mất:

~~~java
when(accounts.findByTenantAndId(
        anyString(), anyString()))
        .thenReturn(account);
~~~

Nếu SUT gửi sai `tenantId`, stub vẫn trả account như mong muốn, test có thể xanh. Đây là vấn đề **mức độ cụ thể của stubbing**, khác với lỗi HTTP adapter.

### 19.1. Giữ assertion cho định danh có ý nghĩa

Nếu hợp đồng yêu cầu chỉ truy vấn tenant A:

~~~java
when(accounts.findByTenantAndId(
        eq("TENANT-A"), eq("ACC-7")))
        .thenReturn(account);
~~~

Và khi việc truyền đúng tenant là phần hợp đồng:

~~~java
verify(accounts).findByTenantAndId(
        "TENANT-A", "ACC-7");
~~~

Không cần verify mọi helper, nhưng các ranh giới liên quan **phân quyền và định danh** nên được bảo vệ cụ thể.

### 19.2. Test ở tầng security thật

Dù unit test xác minh service chọn tenant đúng, framework/middleware có thể cấu hình sai:

- JWT signature validation.
- Role/permission mapping.
- HTTP route authorization.
- CORS/CSRF và session policy.
- Tenant context propagation giữa thread.

Cần test security integration/component ở tầng framework tương ứng, không chỉ mock `Authentication` rồi kết luận route đã được bảo vệ. Tránh sử dụng thông tin đăng nhập hoặc token thật trong test fixture và log.

### 19.3. Audit/correlation ID cũng là contract

`verify(audit).record(...)` chứng minh service phát lời gọi audit. Để kiểm tra một request ID có truyền qua HTTP header, MDC, message event hoặc DB hay không, cần test ở các ranh giới tương ứng. Dùng `ArgumentCaptor` để xem DTO có thể hữu ích trong unit, nhưng không thay việc kiểm tra serialization/propagation thật.

## 20. Mutation testing: test có bắt được sai lệch có ý nghĩa?

Coverage chỉ cho biết một dòng code đã được thực thi, không cho biết assertion có phân biệt đúng/sai.

Ví dụ một unit test chỉ kiểm tra:

~~~java
assertNotNull(service.calculate(
        "VN", new BigDecimal("100.00")));
~~~

Một thay đổi sai từ `RoundingMode.HALF_UP` thành `RoundingMode.DOWN` có thể không làm test fail. Line coverage vẫn cao, nhưng **bằng chứng về rounding yếu**.

### 20.1. Tạo một đột biến có kiểm soát

Với `TaxBillService`, thử thay:

~~~java
.setScale(2, RoundingMode.HALF_UP);
~~~

bằng:

~~~java
.setScale(2, RoundingMode.DOWN);
~~~

Test `roundsHalfUpAtCentBoundary` với subtotal `10.05` và rate `0.10` phải phát hiện khác biệt `1.01` so với `1.00`.

Các đột biến khác:

| Mutation giả lập | Test nên phát hiện |
| --- | --- |
| Bỏ kiểm tra country uppercase | Invalid input test |
| Cho phép rate `1.40` | Out-of-range rate test |
| Tự thay lỗi provider thành rate zero | Provider failure test |
| Đổi route `rates/` thành `rate/` | HTTP adapter test |
| Bỏ header `Accept` | HTTP adapter request-headers test |
| Parse JSON field `tax_rate` thay vì `rate` | Adapter test |
| Chấp nhận HTTP `503` như thành công | Adapter status test |
| Cho ghi đè unique ID không báo lỗi | DB constraint integration test |

Đột biến chỉ có ý nghĩa khi test tương ứng chạy **code thật nơi mutation được đưa vào**. Một unit test mock `TaxRatePort` không thể giết mutation trong `HttpTaxRateAdapter` vì code adapter không chạy.

### 20.2. Mutation score cũng có giới hạn

Một mutation tool có thể tạo nhiều đột biến không tương đương với bug thực, và một số mutation là **equivalent mutants** về mặt hành vi. Không chạy tool rồi tự kết luận mọi mutation sống sót đều là lỗi sản phẩm; hãy phân tích theo rủi ro và contract.

Bài này hướng dẫn cách đánh giá chất lượng; **không thực thi mutation tool hoặc test suite chuyên môn trong bước viết tài liệu**.

## 21. Boundary test và property-based test bổ sung cho mock

Mock không làm một phép tính thuần sai, nhưng test dùng dữ liệu **quá đẹp** dễ bỏ qua lỗi.

Ví dụ mọi test đều dùng `subtotal=100.00`, `rate=0.10`. Rounding không được thử ở biên.

Một bảng test có ý nghĩa:

| Subtotal | Rate | Tax sau HALF_UP | Total |
| ---: | ---: | ---: | ---: |
| 0.00 | 0.10 | 0.00 | 0.00 |
| 1.00 | 0.10 | 0.10 | 1.10 |
| 10.05 | 0.10 | 1.01 | 11.06 |
| 0.05 | 0.10 | 0.01 | 0.06 |
| 100.00 | 0.00 | 0.00 | 100.00 |
| 100.00 | 1.00 | 100.00 | 200.00 |

### 21.1. Dùng JUnit parameterized tests

Nếu thêm dependency `junit-jupiter-params` (được `junit-jupiter` bao gồm trong cấu hình Gradle minh họa), có thể dùng:

~~~java
@ParameterizedTest
@CsvSource({
        "0.00, 0.00, 0.00",
        "1.00, 0.10, 1.10",
        "10.05, 0.10, 11.06",
        "0.05, 0.10, 0.06",
        "100.00, 1.00, 200.00"
})
void totalMatchesBoundaryExamples(
        String subtotal,
        String rate,
        String expectedTotal) {

    when(rates.rateFor("VN"))
            .thenReturn(new BigDecimal(rate));

    TaxBill actual = service.calculate(
            "VN", new BigDecimal(subtotal));

    assertEquals(
            new BigDecimal(expectedTotal),
            actual.total());
}
~~~

Đặt đoạn này trong `TaxBillServiceTest` với các import JUnit `org.junit.jupiter.params.ParameterizedTest` và `org.junit.jupiter.params.provider.CsvSource`. Đây là test bổ sung **bên cạnh tám test chính**, không nằm trong số lượng test được thống kê ở mục 10.

### 21.2. Property/invariant quan trọng hơn nhiều ví dụ ngẫu nhiên

Với rate từ 0 đến 1 và subtotal không âm, có thể kỳ vọng:

- `total >= subtotal`.
- `tax >= 0`.
- `total = subtotal + tax`.
- Cả tax và total có scale hai chữ số.
- Với cùng rate và hai subtotal hợp lệ tăng dần, total không giảm.
- Rate zero cho total bằng subtotal.
- Rate one cho total bằng hai lần subtotal.

Có thể tạo nhiều input hợp lệ một cách xác định với seed cố định, hoặc dùng thư viện property-based testing của dự án. **Không dùng dữ liệu random không ghi seed** rồi làm test CI khó tái hiện.

Bất biến nào cũng phải gắn với contract; với chính sách làm tròn/thuế thực tế phức tạp, không tự áp đặt một invariant sai chỉ vì nó dễ viết.

## 22. Lập danh mục bằng chứng kiểm thử theo ranh giới

Khi review một module có nhiều mock, không cần đếm số mock để kết luận test yếu. Hãy tạo một **evidence register**: mỗi hàng là một ranh giới hoặc failure mode quan trọng.

Ví dụ với hệ thống checkout + thuế:

| Ranh giới | Unit/mock hiện có | Khoảng trống | Test bổ sung | Mức ưu tiên minh họa |
| --- | --- | --- | --- | --- |
| `TaxBillService → TaxRatePort` | Mock rate hợp lệ, null, exception | Logic làm tròn ở biên | Parameterized/property test | Cao |
| `HttpTaxRateAdapter → HTTP` | Unit service mock port | URL/GET/header/JSON/status | Local HTTP adapter test | Cao |
| Consumer → provider thật | Adapter test tự dựng JSON | Contract drift | Provider verification/sandbox | Cao |
| `Checkout → PaymentPort` | Verify charge một lần | API key, timeout, idempotency | Contract + provider sandbox | Rất cao |
| `OrderService → OrderRepo` | Verify save hoặc fake Map | SQL mapping, commit, uniqueness | DB integration | Rất cao |
| `OrderService → BrokerPort` | Verify publish | Serialization và outbox transaction | Schema + broker/outbox integration | Cao |
| Auth middleware → service | Mock principal/tenant | Phân quyền route & context | Security integration | Cao |
| Local retry wrapper | thenThrow rồi thenReturn | Backoff/deadline với scheduler thật | Deterministic retry test | Trung bình–cao |

Trong code review, mỗi dòng nên có thêm **người phụ trách, link tới test, ngày kiểm chứng cuối và residual risk** theo quy trình nhóm. Bảng trên là ví dụ, không phản ánh một hệ thống đang tồn tại cụ thể.

### 22.1. Các nhãn trạng thái có ý nghĩa

Có thể dùng bốn trạng thái cho mỗi failure mode:

- **Covered:** có test đúng lớp, assertion đúng contract, đã chạy và được bảo trì.
- **Partially covered:** chỉ test một phần, ví dụ adapter test local nhưng chưa xác minh provider contract.
- **Accepted risk:** chưa test vì chi phí/lợi ích hoặc hạn chế; lý do và owner được ghi rõ.
- **Open:** rủi ro đáng kể chưa có test hoặc chưa có quyết định.

Tránh trạng thái mơ hồ “có mock = covered”.

### 22.2. Một phương pháp kiểm tra coverage theo chiều rủi ro

Với mỗi mock có tác động lớn:

1. Chỉ ra interface và implementation production.
2. Vẽ đường từ SUT tới hệ thống thực.
3. Ghi những quy tắc được giả định về input/output, lỗi, trạng thái và thời gian.
4. Khoanh vùng code thật **không chạy** trong unit test hiện tại.
5. Đặt tối thiểu một test bổ sung ở lớp cần thiết.
6. Tạo mutation hoặc failure injection tương ứng và kiểm tra assertion có đủ mạnh.
7. Đánh giá phần còn thiếu, ghi residual risk thay vì tự nhận “đã đủ”.

Đây là một cách **review chất lượng bài kiểm thử**, không phải một yêu cầu phải bổ sung mọi loại tool vào từng nhánh.

## 23. Sai lầm thường gặp khi lấp khoảng trống của mock

### 23.1. Thay mọi unit test bằng E2E

E2E đi qua nhiều thành phần nhưng có thể chậm, khó tạo lỗi hiếm và khó xác định nguồn thất bại. Các nhánh tính toán/validation nên tiếp tục được test nhanh ở unit. Thêm E2E có chọn lọc cho các luồng liên thành phần quan trọng.

### 23.2. Viết mock để xác minh chính mock

~~~java
when(rates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

assertEquals(
        new BigDecimal("0.10"),
        rates.rateFor("VN"));
~~~

Test này chủ yếu chứng minh Mockito hoạt động theo stub, không chạy SUT. Kiểm tra logic của `TaxBillService` bằng cách gọi `service.calculate(...)`.

### 23.3. Mock cả adapter khi muốn kiểm tra adapter

Nếu test `HttpTaxRateAdapter` nhưng tạo:

~~~java
HttpTaxRateAdapter adapter =
        mock(HttpTaxRateAdapter.class);
~~~

thì không có HTTP client, URL construction hoặc JSON parsing nào được chạy. Khi mục tiêu là giao thức, dùng **adapter thật** và một server/contract test phù hợp.

### 23.4. Dùng mock HTTP server rồi tuyên bố provider thực khớp

Một server local chỉ phản ánh kỳ vọng do người viết test cấu hình. Nó không tự xác minh provider thật. Gắn contract test với nguồn đáng tin, có versioning và quy trình provider-side verification khi có thể.

### 23.5. Dùng fake DB để “test transaction”

`HashMap.put` không commit/rollback hoặc cưỡng chế unique constraint như DB. Fake có thể kiểm tra trạng thái logic, nhưng transaction phải được kiểm tra trên thành phần có transaction thật.

### 23.6. Giảm mọi lỗi network thành một RuntimeException

Nếu adapter gộp `401`, `429`, `503` và timeout thành cùng một lỗi không phân biệt, policy retry hoặc alerting có thể sai. Cần định nghĩa error taxonomy phù hợp contract và test ở adapter; không nhất thiết viết lại toàn bộ HTTP error parsing trong SUT unit.

### 23.7. Dùng verify(times(1)) như bằng chứng exactly-once

`times(1)` trên một mock chỉ là bằng chứng của một invocation trong test. Nó không kiểm tra crash, retry, multi-instance và durable idempotency.

### 23.8. Bỏ qua dữ liệu không hợp lệ từ dependency

~~~java
when(rates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));
~~~

là happy path. Thêm test rate null, âm, lớn hơn 1 và exception. Ngoài ra, adapter test cần xử lý JSON sai/missing field, không chỉ HTTP 200 hợp lệ.

### 23.9. Chỉ xem line coverage

Một test có thể chạy qua dòng `tax.setScale(...)` mà không assert đúng rounding. Mutation/boundary testing giúp đánh giá sức mạnh assertion. Coverage nên được dùng như tín hiệu hỗ trợ, **không phải tiêu chí duy nhất**.

### 23.10. Để integration test chạm dữ liệu production

Không dùng tài khoản production hoặc tạo thanh toán thật trong bộ test chạy tự động thiếu kiểm soát. Với sandbox/provider smoke test, phải có environment riêng, khóa quyền, dữ liệu giả an toàn và quy tắc cleanup. Kiểm tra credential qua secret management, không hard-code vào test repository.

### 23.11. Viết integration test phụ thuộc thời gian ngủ tùy tiện

`Thread.sleep(500)` để “chờ event đến” có thể làm test flaky. Dùng polling có deadline rõ, future/latch, test clock hoặc một completion signal đáng tin; nếu event eventual consistent, dùng chiến lược chờ có bounded timeout và ghi nhận điều kiện.

### 23.12. Test bị cô lập quá mức khỏi cấu hình thật

Một HTTP adapter test dùng base URI dựng tay có thể không phát hiện lỗi binding cấu hình Spring/profile thực. Nếu production wiring quan trọng, bổ sung một **component/slice test** tạo adapter qua configuration production với config dành cho test, và assert route/credentials được inject đúng (không dùng credential thật).

### 23.13. Test quá sát chi tiết implementation

Nếu một refactor thay `HashMap` bằng immutable map làm nhiều test đỏ dù contract không đổi, có thể test đang verify nội bộ quá mức. Chỉ khóa method call khi nó thật sự là tác động ngoài hoặc quy tắc nghiệp vụ quan trọng.

## 24. Phân tầng CI/CD để kiểm thử bổ sung vẫn bền vững

Không nên chạy provider sandbox qua Internet trong mọi unit test, cũng không nên dời mọi kiểm thử sang một nightly build duy nhất.

Một chiến lược tham khảo:

| Tầng | Khi chạy | Đặc điểm |
| --- | --- | --- |
| Unit Mockito + fake | Mỗi commit/PR | Không mạng, rất nhanh, nhánh nghiệp vụ |
| Adapter HTTP loopback | Mỗi commit/PR nếu ổn định | Client thật, server local, không phụ thuộc provider |
| DB integration/container | PR hoặc pipeline tích hợp | Schema, transaction, query, constraint |
| Consumer/provider contract | Khi thay contract / PR liên quan / pipeline hợp đồng | Bắt sai khác giao thức trước deploy |
| Security/component test | PR hoặc release gate theo rủi ro | Config, auth route, wiring |
| E2E luồng trọng yếu | Release gate hoặc pipeline riêng | End-to-end với dữ liệu được kiểm soát |
| Sandbox/smoke bên thứ ba | Theo lịch, release hoặc sự kiện contract | Giới hạn truy cập/quota/secret, dễ biến động |
| Load/soak/chaos | Pipeline chuyên biệt | Hiệu năng và resilience, không thay unit test |

Mốc thời gian và tần suất là **gợi ý thiết kế**, không phải chuẩn cố định. Chọn theo thời gian build, độ ổn định môi trường, SLA và mức độ rủi ro. Một DB integration test có giá trị cao có thể cần chạy mọi PR nếu nó rẻ và ổn định; một sandbox test dễ rate-limit có thể chạy theo lịch.

### 24.1. Quản lý flaky test

Một test fail ngẫu nhiên không nên bị giải quyết bằng cách tăng sleep vô hạn hoặc bỏ test quan trọng. Hãy:

1. Xác định nguồn nondeterminism: port cố định, network thật, shared state, scheduler, dữ liệu không reset.
2. Dùng cổng động, loopback, fixture độc lập.
3. Chờ completion theo điều kiện với timeout rõ.
4. Ghi log có redaction để điều tra.
5. Phân tầng các test phụ thuộc môi trường ngoài khỏi unit suite.
6. Nếu buộc quarantine một test, ghi owner, điều kiện khôi phục và phạm vi rủi ro chưa được bảo vệ.

Quarantine phải là một quyết định quản lý rủi ro, không phải cách biến test đỏ thành tình trạng bình thường.

### 24.2. Quan hệ giữa kiểm thử và observability

Ngay cả khi có contract/integration test tốt, lỗi production vẫn có thể xảy ra do network, cấu hình, thay đổi provider hoặc dữ liệu chưa từng thấy. Hãy có:

- Metrics theo status/latency.
- Cảnh báo tỷ lệ lỗi/timeout và retry.
- Log được redaction, có correlation ID.
- Trace tại ranh giới adapter khi phù hợp.
- Cách kiểm tra contract drift và rollback.

Đây là **bổ sung cho kiểm thử**, không thay thế kiểm thử. Observability không chứng minh một behavior đúng từ trước; nó giúp phát hiện và phân tích khi behavior khác kỳ vọng.

## 25. Chẩn đoán sự cố bị mock che khuất

Tình huống: unit test `TaxBillService` xanh, nhưng môi trường staging báo lỗi `RateLookupException("Missing textual rate")`.

Thay vì sửa bằng `when(rates.rateFor(anyString())).thenReturn(...)`, hãy phân tích:

**Bước 1 — Tìm lớp phát lỗi.** Lỗi sinh từ `TaxBillService` hay từ `HttpTaxRateAdapter`? Trong ví dụ, message xuất phát từ adapter khi body không đúng shape.

**Bước 2 — Xác định code nào chưa được unit test chạy.** Unit test đang mock `TaxRatePort`, nên bỏ qua Jackson parser và HTTP response.

**Bước 3 — So sánh contract.** Provider trả field `rate` hay `taxRate`, string hay numeric, phiên bản nào? Có evidence từ provider hay chỉ giả định của team?

**Bước 4 — Viết regression test đúng lớp.** Thêm adapter test với body thực tế (đã loại dữ liệu nhạy cảm) để tái hiện; nếu provider đã thay contract, cần thảo luận version/compatibility.

**Bước 5 — Sửa adapter hoặc cấu hình.** Không sửa SUT chỉ để lách lỗi parsing ở adapter nếu nghiệp vụ tính thuế vẫn đúng.

**Bước 6 — Giữ unit test.** Unit test vẫn bảo vệ rounding và validation, còn adapter test mới bảo vệ protocol. Không thay hai lớp bằng một test E2E duy nhất.

**Bước 7 — Đánh giá các sai khác liên quan.** Provider còn thay error body, Content-Type hoặc status code không? Có cần contract/sandbox verification?

**Bước 8 — Ghi residual risk.** Nếu chưa có quyền test provider thật, ghi rõ mức độ bằng chứng hiện có và owner xử lý.

~~~mermaid
flowchart TD
    A["Unit mock xanh, staging lỗi"] --> B["Xác định tầng phát lỗi"]
    B --> C{"Code bị mock có chạy trong unit test?"}
    C -- "Không" --> D["Adapter/contract/integration test"]
    C -- "Có" --> E["Kiểm tra assertion, fixture và nhánh dữ liệu"]
    D --> F{"Giả định từ provider có bằng chứng?"}
    F -- "Chưa" --> G["Provider verification/sandbox"]
    F -- "Có" --> H["Sửa adapter theo contract"]
    E --> I["Sửa test hoặc SUT theo contract"]
    G --> J["Cập nhật evidence register"]
    H --> J
    I --> J
    J --> K["Giữ những test bổ sung không trùng mục tiêu"]
~~~

### 25.1. Ví dụ kết luận sau điều tra

Diễn đạt đúng:

> Lỗi phát sinh ở JSON mapping của adapter, không phải phép tính thuế. Các unit test mock TaxRatePort không chạy mapping nên không thể phát hiện lỗi. Đã bổ sung adapter test cho response shape và cần xác minh contract với provider trước release.

Không diễn đạt:

> Mockito không đủ tốt nên bỏ toàn bộ unit test.

Giải pháp là **bổ sung bằng chứng tại phần bị thay thế**, không phủ nhận giá trị của unit test.

## 26. Bài tập thực hành

### Bài 1 — Lập bản đồ điểm cắt

Vẽ một service gọi repository, payment gateway và message broker. Đánh dấu phần code nào bị thay khi sử dụng ba Mockito mock. Với mỗi điểm cắt, nêu ít nhất một failure mode mà unit test không phát hiện.

### Bài 2 — Phân loại lời khẳng định

Đánh giá ba câu: “verify save chứng minh DB commit”, “stub HTTP response chứng minh provider trả JSON ấy”, “unit test tính tổng chứng minh logic tính toán với rate đã giả định”. Câu nào có bằng chứng phù hợp?

### Bài 3 — Unit test happy path

Dùng `TaxBillService` và mock `TaxRatePort` trả `0.10` cho VN. Assert subtotal/tax/total và verify đúng country code.

### Bài 4 — Unit test rounding

Dùng subtotal `10.05`, rate `0.10`. Assert tax `1.01` và total `11.06`. Thử đổi rounding mode sang DOWN và quan sát assertion nào bắt bug.

### Bài 5 — Boundary input

Viết test reject lowercase country, âm subtotal, subtotal ba chữ số thập phân và country null. Assert không gọi TaxRatePort.

### Bài 6 — Rate bất thường

Test rate null, âm và `1.01`. Giải thích vì sao mock luôn trả rate hợp lệ có thể che thiếu validation của SUT.

### Bài 7 — HTTP path và header

Chạy `HttpTaxRateAdapter` với HTTP server loopback. Assert method GET, path `/api/rates/VN` và header `Accept: application/json`.

### Bài 8 — Giao thức JSON sai

Đổi local response từ `{"rate":"0.10"}` sang `{"tax_rate":"0.10"}`. Test nào phải đỏ? Tại sao unit test của service vẫn có thể xanh?

### Bài 9 — Status lỗi

Cấu hình local provider trả `503`. Assert adapter ném `RateLookupException` và không biến lỗi thành thuế suất 0.

### Bài 10 — Kiểu field không khớp

Trả `{"rate":0.10}` dưới dạng number thay vì string. Nếu hợp đồng provider thực tế cho phép number, cần sửa code/test nào? Vì sao không nên đơn giản sửa cả hai phía theo phỏng đoán?

### Bài 11 — Provider contract

Viết một interaction contract cho GET rate gồm path, Accept header, status, Content-Type, JSON shape và nullability. Nêu cần bước kiểm tra nào từ phía provider để contract có giá trị.

### Bài 12 — Database unique constraint

Một unit test mock repo kiểm tra `save(order)` đúng một lần. Đề xuất DB integration test để chứng minh hai bản ghi cùng order ID bị từ chối theo unique key thật.

### Bài 13 — Transaction và outbox

Mô tả integration test cho invariant “order rollback thì outbox cũng không được commit”. Vì sao một Mockito `InOrder` kiểm tra hai lời gọi không đủ?

### Bài 14 — Hai request đồng thời

Dùng latch/barrier để buộc hai worker cùng thấy trạng thái “chưa tồn tại”. Đề xuất kiểm tra idempotency ở mức service và DB, phân biệt at-most-once local với bảo đảm durable.

### Bài 15 — Retry theo hợp đồng

Với HTTP 429 và 503, xác định trường hợp nào retryable dựa trên một contract giả định đã cho, số lần thử tối đa và tổng deadline. Thiết kế test dùng fake scheduler, không `Thread.sleep`.

### Bài 16 — Security tenant boundary

Một mock repository dùng `anyString()` cho tenant và account ID. Viết test không cho phép service truy cập tenant khác, sau đó đề xuất một security integration test kiểm tra route/auth context.

### Bài 17 — Risk matrix

Cho bốn rủi ro: tính toán sai rounding, HTTP schema drift, duplicate payment và log format khác. Chấm Impact/Likelihood/Detection gap từ 1–5 theo giả định nhóm và giải thích thứ tự ưu tiên kiểm thử.

### Bài 18 — Evidence register

Lập bảng cho một module bạn quen thuộc với các cột: boundary, mock hiện có, failure mode, test bổ sung, trạng thái evidence, owner, residual risk. Không đánh dấu Covered chỉ vì đã `verify` mock.

### Bài 19 — Mutation testing

Đề xuất năm mutation vào `TaxBillService` và `HttpTaxRateAdapter`. Với từng mutation, gắn một test đúng tầng sẽ phát hiện sai khác. Ghi rõ mutation nào unit test không thể bắt vì adapter bị mock.

### Bài 20 — CI theo tầng

Đề xuất thứ tự chạy unit, local adapter, DB integration, provider contract/sandbox và E2E cho một pipeline hạn chế thời gian. Chỉ ra lớp nào có thể chạy offline và lớp nào cần credentials/môi trường riêng.

## 27. Checklist đánh giá khoảng trống của mock

- [ ] Nêu được mock đang thay thế code thật nào.
- [ ] Không diễn giải `verify(mock)` thành bằng chứng I/O ngoài đã thành công.
- [ ] Giữ unit test cho logic và nhánh nghiệp vụ; không bỏ chúng khi thêm integration test.
- [ ] Có bảng failure modes cho những boundary quan trọng.
- [ ] Đã xét HTTP URL/method/header/schema/status nếu mock external API.
- [ ] Đã xét provider contract thật, không chỉ JSON tự viết trong local HTTP server.
- [ ] Biết test adapter thật với HTTP client thật và loopback server.
- [ ] Biết giới hạn local adapter test đối với contract drift của provider.
- [ ] Đã kiểm tra database mapping, query, constraint và commit nếu có persistence.
- [ ] Không coi fake `HashMap` là database có transaction.
- [ ] Đã đánh giá duplicate request và idempotency ở mức durable nếu hệ thống cần.
- [ ] Không gọi `verify(times(1))` là bằng chứng exactly-once qua nhiều JVM.
- [ ] Đã xác định HTTP timeout/retry, error taxonomy, deadline và cancellation theo contract.
- [ ] Không dùng `Thread.sleep` để chờ async tùy tiện.
- [ ] Đã xét event schema/outbox/broker nếu có publish.
- [ ] Đã xét security tenant/auth boundary.
- [ ] Dùng literal hoặc matcher đủ chặt để không che sai định danh quan trọng.
- [ ] Có unit boundary test cho null/invalid/range/rounding.
- [ ] Không chỉ dựa vào line coverage; dùng mutation/invariant khi hữu ích.
- [ ] Test data có tính tái hiện, không dùng random không ghi seed.
- [ ] Phân biệt unit, adapter, provider contract, DB integration và E2E theo bằng chứng cần có.
- [ ] Tránh chạy Internet/prod payment trong unit suite; có môi trường sandbox và cleanup phù hợp.
- [ ] Tạo fixture độc lập, dùng cổng động, loopback và stop server sau test.
- [ ] Không bật `verifyNoMoreInteractions` hoặc mock mọi helper chỉ để tăng số assertion.
- [ ] Có chiến lược quản lý flaky integration tests theo nguyên nhân.
- [ ] Có evidence register với trạng thái Covered/Partial/Accepted/Open cho rủi ro quan trọng.
- [ ] Có owner cho những khoảng trống chưa được bảo vệ.
- [ ] Có thể giải thích chính xác: “Test này chứng minh X, nhưng chưa chứng minh Y”.

## 28. Tóm tắt: mock là điểm cắt có chủ đích, không phải toàn bộ bằng chứng

Khi test cô lập một dependency bằng Mockito, nó **chủ động bỏ qua implementation thật** của dependency đó. Điều này là ưu điểm cho unit test: nhanh, ổn định, tạo được các nhánh lỗi khó gặp. Nhưng nó cũng tạo một câu hỏi phải trả lời: **phần thực tế bị thay thế được kiểm chứng ở đâu?**

Trong ví dụ của bài:

- **Tám unit test Mockito** bảo vệ validation, tính thuế, rounding và cách service phản ứng với rate/exception.
- **Chín adapter test HTTP loopback** bảo vệ URL, method, header, status, Content-Type, JSON parsing và đường đi service–adapter.
- **Provider contract/sandbox verification** bổ sung bằng chứng rằng JSON, status và route do team giả định thật sự là hợp đồng provider.
- Với hệ thống mở rộng có DB/broker/payment, cần **integration/concurrency/idempotency/security tests** ở những ranh giới không thể chứng minh bằng mock.

Không cần chọn giữa “mọi thứ đều mock” và “mọi thứ đều E2E”. Hãy dùng mỗi lớp test để **chứng minh đúng điều nó có khả năng quan sát**, ưu tiên theo rủi ro và giữ mô tả trung thực về phần còn thiếu.

**Ghi nhớ:** chất lượng bộ kiểm thử không nằm ở số `when` và `verify`, mà ở việc **các giả định quan trọng về hệ thống được kiểm tra bằng bằng chứng phù hợp**. Mock giúp cô lập logic; adapter/contract/integration test lấp khoảng trống của boundary; E2E và quan sát production cung cấp thêm tín hiệu ở những nơi có rủi ro giao tiếp và vận hành.







