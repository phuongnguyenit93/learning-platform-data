# Trường hợp phù hợp và giới hạn của giải pháp lưu trong bộ nhớ

Trong module **SPRING_DATA_KEY_VALUE**, Spring Data KeyValue cung cấp cách làm việc với dữ liệu theo mô hình khóa–giá trị thông qua entity, keyspace, `KeyValueTemplate` và repository. Khi kết hợp với adapter lưu bằng `Map`, ứng dụng có thể lưu và truy xuất đối tượng ngay trong bộ nhớ của tiến trình Java.

Giải pháp này hữu ích khi dữ liệu nhỏ, có vòng đời ngắn và có thể tạo lại sau khi ứng dụng khởi động. Nó phù hợp cho thử nghiệm, minh họa, dữ liệu tạm và một số trạng thái chỉ phục vụ một tiến trình. Tuy nhiên, việc dùng Spring Data KeyValue không tự biến một `Map` trong bộ nhớ thành cơ sở dữ liệu bền vững. Khả năng lưu lâu dài, truy vấn, đồng bộ và xử lý đồng thời phụ thuộc vào adapter cùng hệ thống lưu trữ được chọn.

## 1. Hiểu đúng phạm vi của lưu trữ trong bộ nhớ

Với mô hình key-value, ứng dụng gắn một giá trị với một khóa trong một keyspace. Keyspace giúp phân vùng dữ liệu theo nhóm, chẳng hạn `drafts`, `temporary-sessions` hoặc `feature-flags`. Entity mô tả cấu trúc đối tượng; trường định danh xác định khóa dùng để tìm đối tượng. `KeyValueTemplate` cung cấp thao tác ở mức template, còn repository cung cấp cách truy cập theo kiểu Spring Data.

Khi dùng adapter Map, dữ liệu nằm trong cấu trúc dữ liệu của ứng dụng. Có thể hình dung cách tổ chức như sau:

```text
Tiến trình Java
└── Map-backed KeyValueAdapter
    ├── keyspace "drafts"
    │   ├── "draft-101" -> Draft
    │   └── "draft-102" -> Draft
    └── keyspace "temporary-sessions"
        └── "session-abc" -> TemporarySession
```

Đây là dữ liệu gắn với vòng đời của tiến trình và adapter đang giữ Map. Khi tiến trình kết thúc, vùng nhớ đó không còn. Nếu ứng dụng khởi động lại và tạo adapter Map mới, dữ liệu trước đó không tự xuất hiện trở lại.

Ví dụ, một entity có thể khai báo keyspace riêng và một trường định danh:

```java
@KeySpace("drafts")
public class Draft {

    @Id
    private String id;

    private String content;
    private Instant updatedAt;

    // Constructor, getter và setter
}

public interface DraftRepository
        extends KeyValueRepository<Draft, String> {
}
```

Với cấu hình Map repository tương ứng, repository có thể thực hiện các thao tác lưu, tìm và xóa theo định danh. Nếu cần thao tác trực tiếp ở mức template, có thể khởi tạo `KeyValueTemplate` với một `MapKeyValueAdapter`:

```java
KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());
```

Các ví dụ trên minh họa cách sử dụng API. Cấu hình repository, package import và khả năng truy vấn cụ thể cần khớp với phiên bản Spring Data đang dùng.

## 2. Những trường hợp phù hợp

### Học tập, minh họa và kiểm thử

Map adapter thuận tiện khi muốn tập trung học mô hình lập trình Spring Data KeyValue mà chưa cần cài đặt hay vận hành một máy chủ lưu trữ riêng. Có thể dùng nó để minh họa entity, định danh, keyspace, repository và `KeyValueTemplate`.

Trong kiểm thử, dữ liệu có thể được tạo từ fixture trước mỗi test và loại bỏ khi test kết thúc. Cách này giúp kiểm thử repository hoặc luồng nghiệp vụ đơn giản trong môi trường cô lập. Cần chú ý tạo mới hoặc làm sạch adapter giữa các test nếu chúng dùng chung một Spring context; nếu không, dữ liệu từ test trước có thể ảnh hưởng test sau.

### Dữ liệu tạm có thể tạo lại

Lưu trong bộ nhớ phù hợp với dữ liệu chỉ cần tồn tại trong một phiên chạy và không gây hậu quả đáng kể nếu bị mất, ví dụ:

- Kết quả tính toán trung gian trong một tác vụ ngắn.
- Bản nháp tạm trong một phiên làm việc nội bộ, khi người dùng chấp nhận mất bản nháp lúc ứng dụng khởi động lại.
- Trạng thái xử lý tạm của một tiến trình đơn lẻ.
- Dữ liệu mẫu hoặc cấu hình thử nghiệm được nạp lại từ nguồn khác khi khởi động.

Điều kiện quan trọng là ứng dụng phải có cách tạo lại dữ liệu hoặc nghiệp vụ phải chấp nhận việc dữ liệu biến mất. Nếu người dùng kỳ vọng tiếp tục công việc sau khi máy chủ khởi động lại, dữ liệu đó không còn là dữ liệu tạm phù hợp với Map adapter.

### Tra cứu nhanh trong phạm vi một tiến trình

Khi tập dữ liệu nhỏ và ứng dụng chỉ cần truy cập theo khóa, một Map trong heap có thể đáp ứng tốt với ít thành phần vận hành. Ví dụ, một tiến trình thử nghiệm có thể giữ bảng ánh xạ mã trạng thái sang mô tả để phục vụ logic cục bộ.

Không nên suy ra rằng mọi truy vấn đều nhanh chỉ vì dữ liệu nằm trong RAM. Truy cập theo khóa và truy vấn theo thuộc tính khác nhau về cách thực hiện. Việc lọc, sắp xếp hoặc tìm kiếm trên nhiều bản ghi có thể phải duyệt dữ liệu, tùy adapter và cơ chế truy vấn. Hãy đo trên kích thước dữ liệu và kiểu truy vấn thực tế.

### Trạng thái cục bộ không cần chia sẻ

Nếu ứng dụng chạy một instance và trạng thái chỉ có ý nghĩa trong instance đó, lưu trữ trong bộ nhớ có thể là lựa chọn đơn giản. Ví dụ, một công cụ dòng lệnh hoặc ứng dụng demo có thể giữ trạng thái của phiên chạy hiện tại mà không cần chia sẻ với tiến trình khác.

Với ứng dụng web có nhiều instance, mỗi instance thường có vùng nhớ riêng. Khi request tiếp theo được định tuyến sang instance khác, instance đó không tự nhìn thấy Map của instance đầu tiên. Vì vậy, trạng thái cần dùng chung giữa các instance phải đặt ở một hệ thống lưu trữ dùng chung.

## 3. Các giới hạn cần đánh giá

### Không có độ bền dữ liệu qua lần khởi động

Map adapter lưu dữ liệu trong bộ nhớ của tiến trình. Dữ liệu có thể mất khi ứng dụng dừng, tiến trình bị lỗi, container được thay thế hoặc máy chủ khởi động lại. Cơ chế repository không tự tạo file dữ liệu, bản sao lưu hay nhật ký khôi phục.

Không dùng kiểu lưu trữ này làm nguồn dữ liệu chuẩn cho đơn hàng, thanh toán, hồ sơ khách hàng, lịch sử kiểm toán hoặc dữ liệu mà người dùng có quyền kỳ vọng được giữ lại. Những dữ liệu đó cần một kho lưu trữ có độ bền phù hợp, chính sách sao lưu và quy trình khôi phục đã được kiểm chứng.

### Bộ nhớ có giới hạn

Dữ liệu được giữ trong heap nên chiếm bộ nhớ của ứng dụng cùng với object, collection và phần phụ trợ của runtime. Khi số lượng hoặc kích thước bản ghi tăng, heap có thể tăng nhanh, thời gian garbage collection có thể dài hơn và cuối cùng tiến trình có thể hết bộ nhớ.

Một Map đơn giản cũng không mặc nhiên cung cấp giới hạn dung lượng, chính sách loại bỏ phần tử cũ hoặc thời gian hết hạn. Nếu cần cache có giới hạn kích thước, TTL, eviction, thống kê hit/miss hoặc tích hợp quản lý cache, hãy chọn giải pháp cache chuyên dụng và cấu hình các chính sách đó rõ ràng.

### Không chia sẻ dữ liệu giữa các tiến trình

Mỗi tiến trình Java có heap riêng. Hai instance cùng chạy một ứng dụng nhưng dùng Map adapter riêng sẽ có hai tập dữ liệu khác nhau. Việc tăng số replica, triển khai rolling update hoặc chuyển request giữa các instance có thể làm lộ ra khác biệt trạng thái.

Map cục bộ cũng không cung cấp cơ chế đồng bộ dữ liệu giữa các máy, sao chép dự phòng hay tự phục hồi khi một instance bị thay thế. Nếu cần chia sẻ trạng thái, dùng một backend tập trung hoặc một dịch vụ lưu trữ mà các instance cùng truy cập.

### Truy vấn và chỉ mục phụ thuộc adapter

Spring Data KeyValue cung cấp lớp trừu tượng để làm việc với kho key-value, nhưng không bảo đảm mọi adapter có cùng khả năng truy vấn. Một Map có thể hỗ trợ tra cứu trực tiếp theo khóa, trong khi truy vấn theo nhiều thuộc tính, sắp xếp, phân trang hoặc lọc phức tạp có thể cần duyệt dữ liệu hoặc cần cơ chế bổ sung.

Không nên mặc định có chỉ mục phụ, tối ưu truy vấn, ràng buộc duy nhất trên nhiều thuộc tính hay khả năng phân tích dữ liệu như trong một hệ quản trị cơ sở dữ liệu. Hãy kiểm tra khả năng của adapter thực tế và đánh giá độ phức tạp truy vấn trước khi chọn nó cho tập dữ liệu lớn.

### Đồng thời và giao dịch có phạm vi giới hạn

Việc nhiều thread cùng truy cập một Map không đồng nghĩa toàn bộ quy trình nghiệp vụ được thực hiện nguyên tử. Một thao tác đơn lẻ có thể có bảo đảm đồng thời tùy loại Map, nhưng chuỗi thao tác đọc–kiểm tra–ghi vẫn có thể xảy ra race condition nếu không được phối hợp.

Không nên mặc định rằng `@Transactional` sẽ cung cấp đầy đủ rollback, isolation hoặc tính nhất quán giữa nhiều bản ghi cho mọi KeyValueAdapter. Các bảo đảm giao dịch phụ thuộc vào backend và transaction manager được cấu hình. Với Map adapter, cần tự đánh giá cách đồng bộ và tính nguyên tử của từng luồng nghiệp vụ; không dùng nó để thay thế cơ chế giao dịch cần thiết cho nghiệp vụ quan trọng.

### Vận hành, sao lưu và bảo mật

Vì dữ liệu không nằm trong kho lưu trữ độc lập, các công cụ backup và restore của cơ sở dữ liệu không thể tự bảo vệ Map trong heap. Việc quan sát dung lượng, thời gian sống, số lượng phần tử và hành vi loại bỏ dữ liệu cũng cần được thiết kế riêng nếu ứng dụng có yêu cầu vận hành.

Dữ liệu nhạy cảm trong heap vẫn có thể xuất hiện trong heap dump hoặc bị truy cập nếu tiến trình bị xâm nhập. Lưu trong bộ nhớ không thay thế kiểm soát truy cập, giảm thiểu dữ liệu nhạy cảm, mã hóa phù hợp và quản lý bí mật.

## 4. So sánh theo yêu cầu của ứng dụng

| Yêu cầu | Map adapter trong bộ nhớ | Hướng lựa chọn khi vượt giới hạn |
|---|---|---|
| Demo API, học Spring Data KeyValue | Phù hợp | Có thể giữ Map adapter để giảm thành phần cần vận hành |
| Fixture cho test cô lập | Phù hợp | Tạo mới hoặc làm sạch dữ liệu giữa các test |
| Dữ liệu tạm, mất được và tạo lại được | Phù hợp nếu dung lượng nhỏ | Đặt giới hạn vòng đời và dung lượng |
| Cache có TTL, eviction và thống kê | Chỉ phù hợp nếu tự bổ sung đầy đủ chính sách | Dùng cache chuyên dụng như Caffeine hoặc Redis tùy phạm vi |
| Dữ liệu cần tồn tại sau restart | Không phù hợp | Chọn backend có độ bền và backup phù hợp |
| Trạng thái dùng chung giữa nhiều instance | Không phù hợp | Dùng kho lưu trữ hoặc dịch vụ dùng chung |
| Truy vấn phức tạp, nhiều chỉ mục, báo cáo | Thường không phù hợp | Chọn cơ sở dữ liệu hỗ trợ truy vấn tương ứng |
| Giao dịch và tính nhất quán nghiệp vụ nghiêm ngặt | Không nên giả định được đáp ứng | Chọn backend có bảo đảm giao dịch phù hợp |

Các lựa chọn ở cột cuối là hướng tham khảo. Chẳng hạn Redis có thể lưu dữ liệu trong bộ nhớ và có tùy chọn persistence, nhưng mức độ bền vững phụ thuộc cấu hình và vận hành thực tế. Cần đối chiếu yêu cầu với bảo đảm cụ thể của backend thay vì chỉ dựa vào tên công nghệ.

## 5. Cách quyết định trước khi chọn Map adapter

Trước khi dùng Map adapter cho một luồng nghiệp vụ, hãy trả lời các câu hỏi sau:

1. **Dữ liệu có được phép mất không?** Nếu mất dữ liệu sau restart gây sai lệch nghiệp vụ hoặc ảnh hưởng người dùng, cần kho lưu trữ bền vững.
2. **Ai cần nhìn thấy dữ liệu?** Nếu nhiều instance, máy chủ hoặc dịch vụ cần dùng chung, Map cục bộ không đáp ứng.
3. **Dữ liệu có thể lớn đến mức nào?** Ước lượng số bản ghi, kích thước object, tốc độ tăng và ngân sách heap; xác định giới hạn trước khi triển khai.
4. **Cần truy vấn kiểu gì?** Phân biệt tra cứu theo khóa với lọc theo thuộc tính, sắp xếp, phân trang và truy vấn nhiều điều kiện.
5. **Cần bảo đảm đồng thời nào?** Xác định có nhiều thread cập nhật cùng khóa hay nhiều bước cần nguyên tử, rồi kiểm tra khả năng của adapter.
6. **Cần chính sách vòng đời nào?** Nếu dữ liệu cần TTL, eviction, backup, restore hoặc audit, phải chọn giải pháp hỗ trợ và kiểm chứng các chính sách đó.

Ví dụ, một ứng dụng demo quản lý bản nháp chỉ trong một lần chạy có thể dùng Map adapter: dữ liệu nhỏ, chỉ một instance và người dùng chấp nhận tạo lại bản nháp. Một dịch vụ quản lý phiên đăng nhập chạy nhiều replica lại cần nơi lưu trạng thái dùng chung; nếu phiên phải tiếp tục sau khi triển khai lại, nơi lưu đó còn phải đáp ứng yêu cầu độ bền tương ứng.

## 6. Kết luận lựa chọn

Lưu trữ trong bộ nhớ bằng Map adapter là lựa chọn gọn cho học tập, kiểm thử, demo và dữ liệu tạm có thể tái tạo trong một tiến trình. Nó giúp thực hành mô hình entity, keyspace, `KeyValueTemplate` và repository của Spring Data KeyValue mà không cần vận hành một kho dữ liệu riêng.

Khi dữ liệu cần tồn tại qua lần khởi động, được chia sẻ giữa nhiều instance, tăng đến mức khó kiểm soát trong heap, cần truy vấn phong phú hoặc cần giao dịch chặt chẽ, hãy chuyển sang backend đáp ứng các yêu cầu đó. Spring Data KeyValue giúp ứng dụng làm việc qua một mô hình truy cập thống nhất; chất lượng lưu trữ cuối cùng vẫn do adapter và backend quyết định.
