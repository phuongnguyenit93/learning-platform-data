# Giới hạn an toàn khi nhiều kiểu dữ liệu dùng chung keyspace

Keyspace là không gian tên mà Spring Data KeyValue dùng để nhóm các value. Một entity thường được ánh xạ vào keyspace thông qua metadata, chẳng hạn `@KeySpace`, hoặc thông qua cơ chế phân giải keyspace đang được cấu hình. Mỗi value trong keyspace được định vị bằng một key, thường lấy từ thuộc tính `@Id`. Vì vậy, địa chỉ lưu trữ cần được xem là cặp `(keyspace, key)`.

Nhiều kiểu entity có thể được cấu hình cùng một keyspace, nhưng cách tổ chức này tạo ra một ranh giới chia sẻ. Nếu hai kiểu dữ liệu dùng cùng keyspace và cùng key, chúng cùng nhắm đến một vị trí lưu trữ. Nếu key khác nhau, chúng vẫn nằm trong cùng namespace và có thể chịu chung phạm vi truy vấn, dọn dẹp, quản lý vòng đời hoặc giới hạn của adapter. Cần hiểu rõ các hệ quả đó trước khi quyết định chia sẻ keyspace.

## Keyspace không tự phân tách theo kiểu Java

Giả sử ứng dụng có hai entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("records")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructor, getter và setter được lược bỏ.
}

@KeySpace("records")
public class Customer {

    @Id
    private String id;

    private String email;

    // Constructor, getter và setter được lược bỏ.
}
```

Hai lớp cùng khai báo keyspace `records`. Tên lớp khác nhau không tự tạo thêm một thành phần trong địa chỉ key-value. Nếu cả hai entity có ID `100`, địa chỉ logic của chúng đều là `(records, 100)`. Với adapter sử dụng cặp keyspace/key làm vị trí lưu trữ, hai thao tác ghi sẽ nhắm đến cùng một vị trí; thao tác ghi sau có thể thay thế value trước theo ngữ nghĩa của adapter.

Điều quan trọng là phân biệt định danh kiểu Java với định danh lưu trữ. Tên lớp `Product` và `Customer` chỉ phân biệt kiểu trong mã nguồn. Nếu adapter không dùng kiểu entity như một phần của key, sự khác biệt đó không bảo vệ hai bản ghi khỏi va chạm key.

## Các rủi ro khi chia sẻ keyspace

| Rủi ro | Tình huống | Hệ quả có thể xảy ra |
|---|---|---|
| Va chạm key | Hai kiểu entity tạo cùng ID | Một value ghi đè value khác hoặc thao tác nhắm cùng vị trí |
| Đọc sai kiểu | Mã đọc một key nhưng giả định value thuộc kiểu khác | Lỗi chuyển đổi, ép kiểu hoặc dữ liệu nghiệp vụ sai |
| Xóa nhầm | Hai kiểu dùng chung key và một luồng xóa theo key | Value của kiểu còn lại có thể bị xóa |
| Truy vấn lẫn dữ liệu | Query engine làm việc trên namespace chứa nhiều loại value | Kết quả có thể không đúng kỳ vọng về kiểu hoặc điều kiện |
| Dọn dẹp quá rộng | Công việc xóa theo keyspace | Dữ liệu của nhiều kiểu entity cùng bị ảnh hưởng |
| Khó di trú | Một keyspace chứa dữ liệu có cấu trúc và vòng đời khác nhau | Khó thay đổi schema, quy tắc ID hoặc chính sách lưu trữ riêng |

Mức độ cụ thể của từng rủi ro phụ thuộc adapter và query engine. Ví dụ, cách một thao tác xóa theo entity được ánh xạ xuống adapter, hoặc việc query engine lọc theo kiểu entity như thế nào, cần được xác minh trên phiên bản đang dùng. Không nên suy ra rằng mọi adapter đều tự thêm discriminator kiểu dữ liệu hoặc tự cô lập kết quả theo lớp Java.

## Phương án an toàn: tách keyspace theo kiểu entity

Khi các kiểu dữ liệu có vòng đời, quy tắc ID hoặc nhu cầu truy vấn khác nhau, tách keyspace thường là lựa chọn dễ hiểu và ít rủi ro nhất:

```java
@KeySpace("products")
public class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private String email;
}
```

Khi đó, `Product` có ID `100` được lưu tại `(products, 100)`, còn `Customer` có ID `100` được lưu tại `(customers, 100)`. Cùng giá trị ID không còn va chạm vì hai entity thuộc hai namespace khác nhau.

Tách keyspace cũng giúp giới hạn phạm vi của các thao tác quản trị. Có thể thiết kế việc dọn dữ liệu, đo số lượng bản ghi, di trú hoặc thay đổi quy tắc ID riêng cho từng nhóm. Nếu hai kiểu dữ liệu cần chính sách lưu trữ khác nhau, việc tách namespace giúp thể hiện ranh giới đó rõ hơn.

Tên keyspace nên ổn định, có ý nghĩa và được quản lý tập trung. Tránh đặt tên theo môi trường hoặc phiên bản một cách tùy tiện trong metadata của entity, vì thay đổi tên có thể làm ứng dụng tìm dữ liệu ở namespace mới trong khi dữ liệu cũ vẫn còn ở namespace trước đó.

## Khi thực sự cần dùng chung keyspace

Có những trường hợp nhiều kiểu dữ liệu cùng chia sẻ một namespace là chủ ý thiết kế, ví dụ một kho record tổng hợp cần quản lý bằng một adapter và một quy tắc truy cập chung. Khi đó, phải bảo đảm key duy nhất trên toàn bộ namespace, không chỉ duy nhất trong từng kiểu entity.

Một cách đơn giản là thêm tiền tố kiểu vào chính ID:

```java
String productId = "product:p-100";
String customerId = "customer:c-100";
```

Nếu `Product` và `Customer` cùng ở keyspace `records`, hai key sẽ là `product:p-100` và `customer:c-100`. Nên lưu chính giá trị định danh này vào thuộc tính `@Id` để key dùng khi ghi khớp với ID của entity. Tránh chỉ truyền một key có tiền tố qua overload template trong khi thuộc tính ID bên trong entity vẫn chứa giá trị khác, vì các thao tác đọc/cập nhật/xóa dựa trên metadata có thể định vị bằng ID khác.

Một lựa chọn khác là dùng ID ghép có cấu trúc rõ ràng, ví dụ một record key được tạo từ loại dữ liệu và ID nghiệp vụ. Quy tắc mã hóa phải tránh nhập nhằng giữa các thành phần; nối chuỗi bằng dấu phân cách không an toàn nếu chính các thành phần cũng được phép chứa dấu đó mà không có escaping.

Ngay cả khi ID đã có tiền tố, việc chia sẻ keyspace vẫn có nghĩa các kiểu dữ liệu cùng phạm vi namespace. Cần xác định rõ:

- Kiểu dữ liệu nào được phép ghi vào keyspace.
- Ai chịu trách nhiệm tạo ID toàn cục duy nhất trong namespace.
- Truy vấn nào có thể đọc hoặc quét toàn bộ namespace.
- Công việc dọn dẹp có lọc đúng tiền tố và kiểu dữ liệu không.
- Cách xử lý khi đổi tên kiểu, đổi tiền tố hoặc thay đổi định dạng ID.

## Kiểm soát ID và thao tác đồng thời

Không nên dùng quy trình “kiểm tra key chưa tồn tại rồi mới ghi” như cơ chế duy nhất để bảo vệ keyspace dùng chung nếu có nhiều luồng hoặc instance cùng ghi. Hai luồng có thể cùng kiểm tra thấy key chưa tồn tại rồi cùng ghi. Đây là tình huống race condition.

Nếu nghiệp vụ yêu cầu không được ghi đè khi key đã tồn tại, cần kiểm tra adapter/backend có thao tác nguyên tử tương đương `put-if-absent`, insert có bảo đảm duy nhất hoặc compare-and-set hay không. Nếu không có, cần một cơ chế điều phối phù hợp với phạm vi chạy của ứng dụng. Một khóa trong bộ nhớ của một instance không bảo vệ được nhiều instance độc lập.

Với keyspace dùng chung, bộ tạo ID cần tính đến tất cả kiểu entity. Nếu mỗi loại có bộ đếm riêng bắt đầu từ 1, các ID có thể trùng ngay cả khi từng bộ đếm hoạt động đúng. Tiền tố kiểu, UUID hoặc một bộ cấp phát chung có thể giải quyết vấn đề, nhưng phải chọn dựa trên yêu cầu về độ dài, thứ tự và khả năng phối hợp.

## Quy tắc truy vấn và chuyển đổi kiểu

Repository thường được khai báo cho một kiểu entity và dùng metadata của kiểu đó để xác định keyspace cùng thuộc tính ID. Khi nhiều kiểu dùng chung keyspace, không nên mặc định mọi truy vấn đều tự động lọc theo kiểu Java hoặc mọi value trong namespace đều có thể chuyển đổi thành kiểu repository mong đợi.

Trước khi dùng chung namespace, hãy xác minh:

1. Query engine có giới hạn kết quả theo entity type hay chỉ áp dụng điều kiện lên các value trong keyspace?
2. Nếu value có kiểu khác, thao tác chuyển đổi hoặc mapping phản ứng ra sao?
3. Truy vấn theo thuộc tính có tồn tại trên tất cả kiểu entity trong namespace không?
4. Có thao tác nào quét toàn bộ keyspace và trả về value không đồng nhất kiểu không?
5. Repository có dùng đúng keyspace và query mechanism dự kiến không?

Nếu backend có discriminator hoặc metadata kiểu dữ liệu riêng, hãy xác minh cơ chế đó được adapter sử dụng và bảo toàn qua các thao tác ghi, đọc, cập nhật và di trú. Đừng tự thêm một trường `type` vào value rồi giả định query engine sẽ tự hiểu và lọc trường đó; điều này cần được triển khai rõ trong truy vấn hoặc lớp truy cập dữ liệu.

## Vòng đời và dọn dẹp keyspace

Keyspace thường là ranh giới thuận tiện để quản lý nhóm dữ liệu. Khi nhiều kiểu entity dùng chung một keyspace, thao tác dọn toàn bộ namespace có thể ảnh hưởng đến tất cả kiểu đó. Một tác vụ chỉ được thiết kế với mục tiêu xóa record cũ của `Product` có thể vô tình xóa cả record của `Customer` nếu nó xóa theo keyspace mà không lọc key.

Trước khi triển khai công việc dọn dẹp, hãy xác định phạm vi xóa:

- Xóa một entity theo cặp keyspace và ID.
- Xóa các key có tiền tố của một loại dữ liệu.
- Xóa toàn bộ keyspace.

Ba phạm vi này có mức ảnh hưởng khác nhau. Nếu dùng tiền tố ID để phân biệt loại dữ liệu, tác vụ dọn dẹp phải xử lý đúng quy tắc tiền tố và không được giả định mọi key đều có cùng định dạng nếu dữ liệu cũ đã tồn tại.

Khi thay đổi keyspace, cần có kế hoạch di trú dữ liệu. Có thể phải đọc từ namespace cũ, ghi sang namespace mới, xác minh số lượng và nội dung, rồi mới ngừng truy cập namespace cũ. Với dữ liệu trong Map adapter, việc khởi động lại tiến trình có thể làm mất toàn bộ dữ liệu trong map, do đó không thể dùng nó làm nơi duy nhất cho một quy trình di trú cần bảo toàn dữ liệu qua lần khởi động lại.

## Kiểm thử an toàn trước khi chia sẻ keyspace

Một bộ kiểm thử nên mô phỏng ít nhất hai kiểu entity có ID giống nhau và khác nhau:

| Kịch bản | Điều cần xác minh |
|---|---|
| Product và Customer cùng ID, cùng keyspace | Có xảy ra ghi đè hoặc xung đột không? |
| Product và Customer cùng ID, khác keyspace | Hai value có tồn tại độc lập không? |
| Hai kiểu cùng keyspace nhưng ID có tiền tố riêng | Đọc, cập nhật và xóa có định vị đúng value không? |
| Hai luồng cùng tạo một ID | Adapter có bảo vệ thao tác nguyên tử theo yêu cầu không? |
| Truy vấn repository trên keyspace dùng chung | Kết quả có chứa đúng kiểu và đúng điều kiện không? |
| Dọn một loại record | Có làm ảnh hưởng loại record còn lại không? |
| Đổi tên keyspace hoặc tiền tố ID | Có thể đọc dữ liệu cũ và hoàn tất di trú không? |

Nên chạy các kiểm thử này với adapter/backend thực tế và cấu hình gần với triển khai. Kiểm thử trên một Map trong một tiến trình có thể phát hiện va chạm key cơ bản, nhưng không chứng minh được tính duy nhất phân tán, khả năng phục hồi hay ngữ nghĩa truy vấn của backend khác.

## Checklist thiết kế

Trước khi cho nhiều kiểu entity dùng chung keyspace, hãy trả lời:

1. Việc chia sẻ namespace có lợi ích cụ thể nào về truy cập hoặc vận hành?
2. ID có duy nhất trên toàn bộ keyspace hay chỉ trong từng kiểu entity?
3. Adapter có đưa kiểu dữ liệu vào storage key hoặc discriminator không? Bằng chứng ở đâu?
4. Repository và query engine xử lý value thuộc kiểu khác như thế nào?
5. Thao tác xóa và dọn dẹp có thể giới hạn đúng kiểu dữ liệu không?
6. Có cơ chế ngăn ghi đè khi nhiều luồng tạo cùng key không?
7. Quy trình di trú đã tính đến dữ liệu cũ, keyspace cũ và khả năng rollback chưa?

Nếu không có nhu cầu chia sẻ rõ ràng hoặc không thể chứng minh các điều kiện trên, tách keyspace theo kiểu entity thường là thiết kế dễ kiểm soát hơn. Nếu bắt buộc dùng chung, hãy coi tính duy nhất của key, lọc kiểu, truy vấn và dọn dẹp là các hợp đồng phải được thực hiện và kiểm thử rõ ràng.

## Kết luận

Keyspace là một phần của địa chỉ lưu trữ cùng với key. Tên lớp Java không tự cô lập các value nếu nhiều kiểu entity cùng dùng một keyspace. Va chạm ID có thể làm ghi đè hoặc khiến thao tác đọc/xóa nhắm nhầm dữ liệu; ngay cả khi key khác nhau, việc chia sẻ namespace vẫn ảnh hưởng đến truy vấn và dọn dẹp. Tách keyspace theo kiểu dữ liệu là lựa chọn an toàn mặc định. Khi cần chia sẻ, phải thiết kế ID duy nhất trên toàn namespace, kiểm soát truy vấn theo kiểu và kiểm thử các thao tác đồng thời cùng vòng đời dữ liệu.
