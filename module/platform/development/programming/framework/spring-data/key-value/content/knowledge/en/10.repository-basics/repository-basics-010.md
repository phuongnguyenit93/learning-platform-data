# Phân biệt thao tác tập hợp với bảo đảm nguyên tử của toàn bộ thao tác

Repository có thể nhận một tập entity hoặc ID trong một lời gọi, chẳng hạn `saveAll`, `deleteAll(entities)` hay `deleteAllById(ids)`. Đây là **thao tác tập hợp** ở cấp API: caller gửi nhiều phần tử để xử lý trong cùng một yêu cầu. Điều đó không tự chứng minh rằng toàn bộ phần tử được ghi hoặc xóa theo tính chất **tất cả hoặc không có gì**.

Trong Spring Data KeyValue, Repository chuyển các yêu cầu xuống `KeyValueOperations`, `KeyValueTemplate` và `KeyValueAdapter`. Khả năng xử lý theo lô, mức nguyên tử của từng key, giao dịch bao trùm nhiều key và cách phục hồi khi lỗi phụ thuộc vào implementation cùng backend. Với `MapKeyValueAdapter`, dữ liệu nằm trong bộ nhớ; không nên suy ra rằng một lời gọi `saveAll` tạo ra giao dịch bền vững hoặc nguyên tử trên toàn bộ tập dữ liệu.

## 1. Thao tác tập hợp nói về số lượng phần tử

Các phương thức Repository thường gặp gồm:

```java
repository.saveAll(customers);
repository.deleteAll(customers);
repository.deleteAllById(customerIds);
repository.deleteAll();
```

Những phương thức này giúp caller biểu đạt ý định xử lý nhiều entity hoặc ID. Chúng có thể giúp mã gọi gọn hơn và cho phép implementation tối ưu cách tương tác với adapter/backend. Tuy nhiên, chữ “all” trong tên phương thức mô tả phạm vi phần tử của yêu cầu, không phải cam kết transaction cho toàn bộ tập hợp.

Ví dụ:

```java
import java.util.List;

List<Customer> customers = List.of(
        new Customer("C-100", "Linh"),
        new Customer("C-101", "Minh"),
        new Customer("C-102", "An")
);

Iterable<Customer> saved = customerRepository.saveAll(customers);
```

Đoạn mã gửi ba entity vào một lời gọi `saveAll`. Từ riêng lời gọi này, caller chưa thể kết luận backend sẽ gửi một lệnh duy nhất, thực hiện một vòng lặp, chia thành nhiều nhóm hay dùng transaction. Cần xem implementation và adapter thực tế để biết cách thực thi.

## 2. Nguyên tử là bảo đảm về kết quả khi có lỗi

Một thao tác có tính nguyên tử theo nghĩa all-or-nothing có hai kết quả quan sát được:

- Toàn bộ thay đổi trong phạm vi giao dịch được áp dụng.
- Không thay đổi nào trong phạm vi đó được giữ lại nếu giao dịch thất bại.

Đây là một bảo đảm về tính toàn vẹn khi có lỗi, khác với việc API nhận nhiều phần tử. Có thể phân biệt ba mức:

| Mức | Phạm vi | Câu hỏi cần trả lời |
|---|---|---|
| Nguyên tử một key | Một thao tác đọc/ghi/xóa trên một key | Một value có bị ghi dở hoặc quan sát ở trạng thái trung gian không? |
| Nguyên tử một nhóm key | Nhiều key được cập nhật như một đơn vị | Nếu một key thất bại, các key còn lại có được rollback không? |
| Nguyên tử toàn nghiệp vụ | Nhiều thao tác lưu trữ và có thể cả bước nghiệp vụ khác | Toàn bộ nghiệp vụ có thể được xem là thành công hoặc thất bại cùng nhau không? |

Backend có thể bảo đảm thao tác đơn lẻ nhưng không hỗ trợ transaction nhiều key. Một backend khác có thể hỗ trợ batch request nhưng vẫn cho phép một phần phần tử thành công. Vì vậy, cần xác định rõ mức nguyên tử mà nghiệp vụ yêu cầu.

## 3. Vì sao `saveAll` không đồng nghĩa với transaction?

Giả sử ứng dụng lưu ba khách hàng bằng `saveAll`. Trong lúc xử lý, backend gặp lỗi ở phần tử thứ ba. Nếu implementation thực hiện các thao tác độc lập và không có transaction bao trùm, hai phần tử đầu có thể đã được ghi trước khi lỗi xảy ra.

```mermaid
flowchart TD
    A[saveAll: C-100, C-101, C-102] --> B[Thực thi các thao tác ghi]
    B --> C[C-100 được ghi]
    C --> D[C-101 được ghi]
    D --> E[Lỗi khi ghi C-102]
    E --> F{Có transaction all-or-nothing?}
    F -->|Có và rollback thành công| G[Không giữ thay đổi của batch]
    F -->|Không| H[C-100 và C-101 có thể vẫn tồn tại]
```

Đây là tình huống có thể gặp khi một batch được thực hiện bằng nhiều thao tác độc lập. Một implementation khác có thể dùng API batch của backend hoặc transaction. Hành vi cụ thể phải được xác minh; tên `saveAll` không cho biết đủ thông tin.

Các yếu tố cần kiểm tra:

1. Repository implementation có lặp qua từng entity hay chuyển tiếp một thao tác tập hợp xuống Template/adapter?
2. Adapter có API batch riêng không?
3. Backend có hỗ trợ transaction hoặc batch atomic không?
4. Transaction manager nào quản lý thao tác và adapter có tham gia transaction đó không?
5. Khi một phần tử lỗi, implementation có rollback được những thay đổi trước đó không?

## 4. Phân biệt batch request, transaction và atomic operation

Ba khái niệm này có thể xuất hiện cùng nhau nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Điều không thể tự suy ra |
|---|---|---|
| Batch request | Gom nhiều thao tác vào một yêu cầu để giảm overhead hoặc tăng throughput | Không tự bảo đảm tất cả phần tử cùng thành công hoặc cùng rollback |
| Transaction | Nhóm thao tác vào một phạm vi commit/rollback do transaction manager/backend quản lý | Không có hiệu lực nếu backend hoặc adapter không tham gia transaction tương ứng |
| Atomic operation | Một thao tác được backend thực hiện như một đơn vị không thể quan sát trạng thái dở dang theo phạm vi được cam kết | Không tự mở rộng từ một key sang toàn bộ batch nhiều key |

Ví dụ, một API backend có thể nhận danh sách 500 lệnh và xử lý trong một network round trip. Nếu backend cho phép một số lệnh thành công còn các lệnh khác thất bại, đó là batch nhưng không phải một transaction all-or-nothing.

Ngược lại, một transaction có thể gồm nhiều câu lệnh hoặc thao tác riêng biệt nhưng chỉ commit khi tất cả đều thành công. Cần kiểm tra phạm vi transaction có bao trùm đúng các key và thao tác nghiệp vụ hay không.

## 5. `@Transactional` cần backend và transaction manager hỗ trợ

Gắn `@Transactional` lên service không tự tạo khả năng rollback cho mọi kho key–value. Spring transaction chỉ điều phối những tài nguyên tham gia vào transaction manager đang được cấu hình. Adapter và backend phải cung cấp cơ chế tương ứng, và các thao tác phải thực sự chạy trong phạm vi transaction đó.

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerImportService {

    private final CustomerRepository repository;

    public CustomerImportService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void importCustomers(List<Customer> customers) {
        repository.saveAll(customers);
    }
}
```

Đoạn mã thể hiện ý định chạy import trong transaction của Spring. Để lời gọi này có all-or-nothing, ứng dụng phải có transaction manager phù hợp, backend hỗ trợ transaction cho các thao tác liên quan và adapter tham gia đúng cơ chế đó. Chỉ thêm annotation không chứng minh các điều kiện này đã thỏa mãn.

Với `MapKeyValueAdapter`, không nên mặc định có transaction manager có thể rollback một tập thay đổi Map như một giao dịch bền vững. Nếu dùng Map để học hoặc test, hãy kiểm tra giới hạn của adapter thay vì dùng kết quả test đó để kết luận về transaction trên backend khác.

## 6. Các tình huống lỗi cần dự liệu

Khi xử lý nhiều phần tử, lỗi có thể xuất hiện ở nhiều thời điểm:

| Tình huống | Rủi ro | Câu hỏi thiết kế |
|---|---|---|
| Lỗi trước khi ghi phần tử đầu tiên | Không có dữ liệu nào được thay đổi, nếu lỗi xảy ra trước thao tác ghi | Caller nhận được lỗi rõ ràng không? |
| Lỗi giữa batch | Một phần tử đầu đã được ghi, phần còn lại chưa xử lý | Có rollback không? Làm sao xác định phần tử đã thành công? |
| Timeout sau khi backend đã xử lý | Caller không biết chắc thao tác đã commit hay chưa | Có thể đọc lại trạng thái hoặc dùng request ID để đối soát không? |
| Một phần tử bị trùng key | Batch có thể dừng hoặc tiếp tục tùy implementation | Chính sách là từ chối toàn bộ, bỏ qua phần tử trùng hay cập nhật? |
| Tiến trình dừng giữa các lần ghi | Trạng thái dở dang có thể còn lại | Có checkpoint hoặc quy trình tiếp tục an toàn không? |
| Nhiều tiến trình cùng sửa một entity | Ghi đè lẫn nhau hoặc mất cập nhật | Có optimistic locking, compare-and-set hoặc phiên bản dữ liệu không? |

Không nên giả định một exception luôn có nghĩa không có phần tử nào được ghi. Với lỗi timeout hoặc lỗi kết nối, backend có thể đã xử lý yêu cầu nhưng phản hồi không tới được caller. Cần thiết kế cơ chế đối soát để xác định trạng thái thực tế.

## 7. Thiết kế import lớn theo từng phần

Khi import số lượng lớn, chia dữ liệu thành chunk giúp kiểm soát bộ nhớ, thời gian xử lý và phạm vi lỗi. Tuy nhiên, mỗi chunk thành công có thể được giữ lại ngay cả khi chunk sau thất bại, trừ khi có transaction bao trùm toàn bộ quá trình.

```java
import java.util.List;

public void importInChunks(List<Customer> customers, int chunkSize) {
    for (int start = 0; start < customers.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, customers.size());
        List<Customer> chunk = customers.subList(start, end);

        customerRepository.saveAll(chunk);
    }
}
```

Đoạn mã trên chia danh sách thành các phần nhỏ và gọi `saveAll` cho từng phần. Nó không cung cấp transaction cho toàn bộ danh sách. Nếu chunk thứ ba thất bại, hai chunk trước có thể đã được lưu. Cần xác định rõ đây có phải hành vi chấp nhận được của quy trình import hay không.

Một quy trình import có thể ghi nhận tiến độ theo chunk:

- Mỗi chunk có mã hoặc khoảng ID để xác định phạm vi.
- Chỉ đánh dấu chunk hoàn tất sau khi xác minh thao tác lưu thành công.
- Có thể chạy lại chunk thất bại mà không tạo bản ghi trùng hoặc nhân đôi hiệu ứng.
- Ghi nhận lỗi theo phần tử nếu cần tiếp tục các phần tử hợp lệ.
- Có quy trình đối soát để phát hiện phần tử đã ghi nhưng chưa được đánh dấu hoàn tất.

## 8. Idempotency và retry sau lỗi một phần

Khi một batch thất bại, retry toàn bộ batch có thể an toàn hoặc gây tác dụng phụ tùy loại thao tác.

| Thao tác | Khả năng retry | Lưu ý |
|---|---|---|
| Ghi đè cùng một value tại cùng key với cùng nội dung | Thường có tính idempotent nếu backend giữ ngữ nghĩa put/replace | Cần xét các trigger hoặc side effect đi kèm |
| Xóa cùng một key | Có thể idempotent nếu xóa key không tồn tại được chấp nhận | Xác minh hợp đồng xóa và xử lý not-found |
| Tăng bộ đếm | Không idempotent nếu gửi lại sẽ tăng thêm lần nữa | Cần operation ID, deduplication hoặc compare-and-set |
| Thêm phần tử vào danh sách | Có thể tạo phần tử trùng khi retry | Cần key duy nhất hoặc cơ chế chống lặp |
| Gửi thông báo sau khi lưu | Có thể gửi lặp nếu không có deduplication | Tách side effect và lưu trạng thái gửi phù hợp |

Thiết kế retry cần biết thao tác đã được backend thực hiện hay chưa. Nếu không thể xác định chắc chắn sau timeout, một request ID ổn định hoặc khóa idempotency có thể giúp backend/ứng dụng nhận diện lần thực hiện lặp.

## 9. Khi cần all-or-nothing, chọn chiến lược phù hợp

Nếu nghiệp vụ yêu cầu toàn bộ tập thay đổi phải cùng thành công, hãy lựa chọn một cơ chế có bảo đảm rõ ràng:

1. **Transaction của backend:** dùng backend và adapter hỗ trợ transaction bao trùm mọi key liên quan; kiểm tra rollback bằng integration test trên đúng backend.
2. **Atomic batch:** dùng batch atomic nếu backend có hợp đồng đó và phạm vi batch đủ bao trùm nghiệp vụ.
3. **Staging rồi chuyển trạng thái:** ghi dữ liệu vào vùng staging, xác minh đủ dữ liệu, sau đó chuyển trạng thái hoặc công bố một marker để người đọc chỉ thấy tập đã hoàn tất. Cách này cần backend hỗ trợ thao tác chuyển trạng thái phù hợp.
4. **Saga/compensation:** nếu không có transaction phân tán, định nghĩa thao tác bù để khôi phục trạng thái nghiệp vụ khi một bước sau thất bại.
5. **Eventual consistency:** chấp nhận trạng thái trung gian, lưu tiến độ và dùng tác vụ đối soát để hoàn tất hoặc sửa sai.

Không phải phương án nào cũng phù hợp với mọi backend. Cần chọn dựa trên yêu cầu nhất quán, kích thước batch, thời gian xử lý và khả năng phục hồi.

## 10. Kiểm thử đúng bảo đảm của adapter

Kiểm thử `saveAll` thành công chỉ xác nhận các phần tử mong đợi được lưu trong tình huống không lỗi. Để kiểm tra atomicity, cần tạo lỗi có kiểm soát ở giữa quá trình và quan sát trạng thái sau lỗi.

Các bài kiểm thử quan trọng:

1. Ghi một batch hợp lệ và xác nhận mọi phần tử có thể được đọc lại.
2. Gây lỗi ở một phần tử giữa batch và xác định những phần tử nào đã được lưu.
3. Nếu backend tuyên bố transaction, xác nhận rollback loại bỏ toàn bộ thay đổi trong phạm vi giao dịch.
4. Kiểm tra hành vi khi key trùng và khi một ID không tồn tại.
5. Kiểm tra timeout sau khi gửi yêu cầu và xác định cách đối soát trạng thái.
6. Chạy lại một batch hoặc chunk để xác nhận tính idempotent theo thiết kế.
7. Kiểm tra cập nhật đồng thời nếu nhiều instance có thể xử lý cùng tập dữ liệu.

Unit test với mock Repository có thể xác minh service gọi `saveAll` hoặc chia chunk đúng cách, nhưng không xác minh transaction của adapter. Cần integration test với backend thật để kiểm chứng các bảo đảm transaction, batch và concurrency.

## 11. Ghi nhớ

- `saveAll`, `deleteAll(Iterable)` và `deleteAllById` là API xử lý nhiều phần tử; chữ “all” không tự cam kết all-or-nothing.
- Batch request có thể giảm overhead nhưng vẫn cho phép thành công một phần.
- Atomicity có phạm vi: một key, một nhóm key hoặc toàn bộ nghiệp vụ. Không suy rộng bảo đảm ở một key cho toàn batch.
- `@Transactional` chỉ có hiệu lực khi transaction manager, adapter và backend phối hợp hỗ trợ transaction tương ứng.
- Khi không có transaction, lỗi giữa batch có thể để lại thay đổi một phần. Cần thiết kế checkpoint, đối soát, retry idempotent hoặc compensation.
- Chia chunk giúp kiểm soát quy mô xử lý nhưng thường làm mỗi chunk trở thành một đơn vị tiến độ riêng; lỗi chunk sau không tự hoàn tác chunk trước.
- Kiểm thử atomicity phải gây lỗi giữa thao tác và quan sát dữ liệu sau lỗi trên đúng adapter/backend triển khai.

