# Đóng hộp, mở hộp và các biểu diễn giá trị động khi có áp dụng

> **Chương:** Biểu diễn dữ liệu  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích cách một giá trị được chuyển giữa dạng lưu trữ trực tiếp và dạng đối tượng/giá trị tổng quát, vì sao một số runtime cần boxing và unboxing, cũng như cách các hệ thống biểu diễn giá trị có kiểu động.

## 1. Vì sao cần đóng hộp và mở hộp?

Trong khi chạy, chương trình xử lý nhiều loại giá trị: số nguyên, số thực, ký tự, giá trị đúng/sai, tham chiếu đến đối tượng, cấu trúc dữ liệu và dữ liệu không đồng nhất. Mỗi loại có thể có kích thước, cách lưu và quy tắc thao tác khác nhau.

Một số thành phần của phần mềm cần làm việc với nhiều loại giá trị thông qua **một giao diện lưu trữ hoặc truyền nhận chung**. Ví dụ:

- Một danh sách cần chứa cả số, chuỗi và đối tượng.
- Một hàng đợi sự kiện cần lưu payload có loại khác nhau.
- Một API tổng quát cần nhận giá trị mà kiểu cụ thể chỉ được xác định lúc chạy.
- Một hệ thống phản chiếu (reflection) cần biểu diễn giá trị để có thể kiểm tra kiểu và thao tác động.
- Một thư viện hoặc ranh giới giao tiếp cần chuẩn hóa cách truyền các giá trị khác nhau.

Một giải pháp là chuyển một giá trị có biểu diễn cụ thể sang một dạng tổng quát hơn. Trong những mô hình nhất định, thao tác này được gọi là **boxing (đóng hộp)**. Khi cần lấy lại giá trị theo dạng cụ thể, hệ thống thực hiện **unboxing (mở hộp)**.

Không phải runtime nào cũng cần boxing. Một hệ thống có thể lưu giá trị trực tiếp, dùng tagged union, thanh ghi ảo, con trỏ hoặc một biểu diễn khác mà không tạo đối tượng hộp riêng. Vì vậy, mục tiêu của bài là hiểu **vấn đề biểu diễn và đánh đổi**, không mặc định một kỹ thuật là bắt buộc.

Sau bài học, bạn cần có khả năng:

1. Phân biệt giá trị trực tiếp, tham chiếu và giá trị được đóng hộp.
2. Giải thích boxing và unboxing theo góc nhìn biểu diễn runtime.
3. Nhận diện tagged value, tagged union, boxed object và một số cách biểu diễn giá trị động.
4. Phân tích vòng đời, identity, aliasing, quản lý bộ nhớ và lỗi khi mở hộp.
5. Đánh giá chi phí và biết khi nào một ranh giới dữ liệu có thể làm phát sinh boxing.

## 2. Trước hết: một giá trị được biểu diễn như thế nào?

Một giá trị ở mức khái niệm có thể được mô tả bởi:

- **Nội dung (payload):** thông tin mà chương trình cần, chẳng hạn số 42 hoặc ký tự A.
- **Loại (type):** quy tắc diễn giải và các thao tác hợp lệ đối với nội dung.
- **Vị trí lưu (storage):** thanh ghi, stack, heap, vùng dữ liệu, đối tượng hoặc nơi khác.
- **Cách truy cập:** giá trị được đọc trực tiếp, qua tham chiếu, handle hay phép tra cứu.
- **Vòng đời (lifetime):** thời điểm giá trị được tạo, còn hợp lệ và được thu hồi.

Ví dụ, số nguyên 42 có thể được lưu trực tiếp trong một thanh ghi hoặc ô nhớ có kích thước cố định. Một đối tượng mô tả số 42 cũng có thể được lưu ở nơi khác, còn biến chỉ giữ tham chiếu đến đối tượng đó.

~~~mermaid
flowchart LR
    A["Giá trị số 42"] --> B["Dạng trực tiếp"]
    A --> C["Dạng đóng hộp"]
    B --> D["Payload nằm trực tiếp trong ô lưu"]
    C --> E["Biến giữ tham chiếu/handle"]
    E --> F["Đối tượng hộp chứa payload và metadata"]
~~~

Đây là hai cách biểu diễn khái niệm. Cách triển khai thực tế có thể dùng thanh ghi, stack, heap, handle, tagged pointer hoặc một dạng tối ưu khác.

### 2.1. Giá trị trực tiếp

Ở dạng trực tiếp (unboxed/direct representation), payload được lưu ngay trong ô dữ liệu mà chương trình đang sử dụng. Ví dụ, một số nguyên có thể chiếm một word hoặc một phần của word theo kiến trúc và quy ước của runtime.

Ưu điểm thường gặp:

- Không cần thêm đối tượng bao quanh chỉ để giữ payload.
- Có thể truy cập và thao tác ít lớp gián tiếp hơn.
- Dễ bố trí liên tục trong mảng hoặc vùng dữ liệu có kiểu đồng nhất.

Giới hạn: dạng trực tiếp có thể cần biết trước kích thước và cách diễn giải. Nếu một ô lưu trữ phải chứa nhiều loại giá trị khác nhau, runtime cần thêm cách phân biệt loại và kích thước.

### 2.2. Giá trị tham chiếu

Ở dạng tham chiếu, biến lưu địa chỉ, con trỏ hoặc handle trỏ đến dữ liệu được quản lý ở nơi khác. Dữ liệu có thể là một đối tượng phức tạp, một vùng heap hoặc một cấu trúc do runtime quản lý.

Tham chiếu không phải bản thân payload. Khi đọc nội dung, chương trình có thể phải đi qua một bước gián tiếp. Tham chiếu cũng có thể mang identity: hai biến cùng trỏ đến một đối tượng có thể quan sát cùng trạng thái thay đổi.

### 2.3. Không nên đồng nhất stack với giá trị trực tiếp, heap với boxing

Giá trị trực tiếp có thể nằm trên stack, trong thanh ghi hoặc trong mảng; một đối tượng đã boxing thường được cấp phát trên heap trong nhiều mô hình nhưng không phải quy luật tuyệt đối. Runtime có thể tối ưu và đặt đối tượng hộp ở stack, loại bỏ phép cấp phát hoặc giữ payload ở dạng khác nếu không làm thay đổi hành vi quan sát được.

**Địa điểm lưu trữ** và **cách biểu diễn giá trị** là hai chiều cần phân biệt.

## 3. Boxing — chuyển giá trị sang dạng được đóng hộp

**Boxing** là thao tác chuyển một giá trị có biểu diễn cụ thể sang một biểu diễn tổng quát hơn, thường bằng cách tạo một đối tượng/ô chứa payload và thông tin cần để runtime nhận diện hoặc thao tác với nó.

Mô hình khái niệm:

~~~text
giá_trị = 42
hộp = box(giá_trị)
~~~

Sau thao tác:

- Payload vẫn biểu diễn giá trị 42.
- Một đối tượng hoặc cấu trúc đại diện có thể được tạo.
- Biến hộp giữ tham chiếu/handle đến biểu diễn đó.
- Runtime có thể ghi nhận loại, kích thước hoặc metadata khác cần cho thao tác tổng quát.

~~~mermaid
flowchart TD
    A["Giá trị trực tiếp: 42"] --> B["Boxing"]
    B --> C["Tạo biểu diễn hộp"]
    C --> D["Metadata: loại, trạng thái quản lý nếu cần"]
    C --> E["Payload: 42"]
    C --> F["Tham chiếu/handle đến hộp"]
~~~

### 3.1. Vì sao runtime cần boxing?

Các tình huống có thể cần hoặc có lợi khi boxing:

| Tình huống | Vấn đề biểu diễn | Vai trò có thể có của boxing |
|---|---|---|
| **Danh sách không đồng nhất** | Một vùng chứa nhận nhiều loại giá trị | Chuẩn hóa các phần tử thành dạng đối tượng chung |
| **API tổng quát** | API cần giữ hoặc trả về giá trị mà kiểu cụ thể thay đổi | Đưa giá trị về dạng có thể lưu qua cùng một giao diện |
| **Reflection/dynamic invocation** | Công cụ cần kiểm tra và thao tác giá trị lúc chạy | Đóng gói giá trị kèm thông tin loại |
| **Event/message payload** | Hàng đợi nhận nhiều loại thông điệp | Lưu payload theo một giao ước chung |
| **Ranh giới thư viện** | Một phía yêu cầu dạng tham chiếu/đối tượng | Chuyển giá trị sang dạng tương thích với giao ước |

Những trường hợp trên là ví dụ, không có nghĩa tất cả đều bắt buộc boxing. Một runtime có thể dùng tagged value, union, handle hoặc một dạng biểu diễn động khác để giải quyết cùng vấn đề.

### 3.2. Boxing có nhất thiết cấp phát heap không?

Không nhất thiết trong mọi trường hợp. Một mô hình truyền thống có thể tạo đối tượng trên heap, nhưng trình tối ưu có thể:

- **Escape analysis:** xác định hộp không thoát khỏi phạm vi cần thiết.
- **Scalar replacement:** thay đối tượng hộp bằng các giá trị thành phần riêng lẻ.
- **Stack allocation:** giữ dữ liệu trong vùng có vòng đời cục bộ nếu mô hình cho phép.
- **Eliminate allocation:** loại bỏ cấp phát nếu đối tượng không cần tồn tại như một thực thể quan sát được.
- **Use immediate/tagged representation:** biểu diễn giá trị trực tiếp trong word có tag, không tạo hộp riêng.

Vì vậy, khi phân tích hiệu năng, cần phân biệt **boxing ở mức ngữ nghĩa/kiểu dữ liệu** với **cấp phát đối tượng thực sự sau tối ưu**.

## 4. Unboxing — lấy lại giá trị cụ thể

**Unboxing** là thao tác lấy payload từ biểu diễn đã được đóng hộp và đưa nó về dạng cụ thể mà thao tác tiếp theo cần.

~~~text
hộp = box(42)
giá_trị = unbox(hộp, kiểu_số_nguyên)
~~~

Runtime hoặc thành phần thực hiện cần biết kiểu mong đợi để diễn giải payload đúng. Tùy mô hình, unboxing có thể:

- Kiểm tra tag/descriptor của hộp.
- Kiểm tra kiểu thực tế có tương thích với kiểu mong đợi không.
- Đọc payload và sao chép về ô lưu trực tiếp.
- Trả về giá trị hoặc tham chiếu đến vùng dữ liệu bên trong.
- Báo lỗi nếu hộp rỗng, sai loại hoặc không còn hợp lệ.

~~~mermaid
flowchart TD
    A["Tham chiếu/handle đến hộp"] --> B["Unboxing"]
    B --> C["Kiểm tra hộp và kiểu thực tế"]
    C --> D{"Kiểu tương thích?"}
    D -->|Có| E["Đọc payload"]
    D -->|Không| F["Báo lỗi kiểu / giá trị không hợp lệ"]
    E --> G["Giá trị cụ thể"]
~~~

### 4.1. Unboxing không phải lúc nào cũng là phép ép kiểu

Unboxing và conversion là hai thao tác khác nhau:

- **Unboxing:** lấy giá trị đã được lưu trong một biểu diễn hộp và khôi phục dạng cụ thể theo hợp đồng.
- **Conversion/cast:** chuyển một giá trị từ kiểu hoặc miền giá trị này sang kiểu/miền khác.

Ví dụ, lấy số nguyên 42 từ một hộp chứa số nguyên là unboxing. Chuyển 42 thành số thực 42.0 là conversion. Một runtime có thể thực hiện cả hai bước liên tiếp, nhưng không nên gọi mọi chuyển đổi là unboxing.

### 4.2. Lỗi có thể phát sinh

| Tình huống | Vì sao lỗi? | Cách xử lý cần xác định |
|---|---|---|
| Hộp rỗng/null | Không có payload để đọc | Kiểm tra null/optional trước khi unbox |
| Sai kiểu | Payload thực tế không phù hợp kiểu mong đợi | Kiểm tra tag/descriptor, báo lỗi kiểu |
| Payload không còn hợp lệ | Đối tượng đã hết vòng đời hoặc handle không hợp lệ | Bảo đảm ownership và lifetime |
| Sai bố cục/phiên bản | Bên đọc hiểu cấu trúc khác bên tạo | Kiểm tra định dạng và version |
| Giá trị không biểu diễn được | Có conversion kèm theo bị tràn hoặc mất chính xác | Xác định rõ quy tắc conversion |

Unboxing có thể an toàn nếu kiểu và vòng đời được bảo đảm bởi hệ thống kiểu hoặc runtime. Nếu dữ liệu đến từ nguồn động/không tin cậy, cần kiểm tra trước khi truy cập payload.

## 5. Ví dụ: vùng chứa tổng quát

Giả sử một hệ thống có danh sách chứa nhiều loại giá trị:

~~~text
items = []
items.add(12)
items.add("báo cáo")
items.add(true)
~~~

Nếu vùng chứa chỉ lưu tham chiếu đến đối tượng chung, runtime có thể cần chuyển số 12 và giá trị đúng/sai sang biểu diễn hộp, trong khi chuỗi vốn đã là một đối tượng tham chiếu. Khi đọc lại:

~~~text
number = unbox(items[0], số_nguyên)
title = cast_reference(items[1], chuỗi)
flag = unbox(items[2], logic)
~~~

Đây chỉ là một mô hình minh họa. Một runtime khác có thể lưu các phần tử bằng **tag + payload**, không tạo đối tượng hộp riêng cho từng phần tử.

### 5.1. Dữ liệu sau khi boxing

| Phần tử | Giá trị ban đầu | Cách biểu diễn có thể dùng |
|---|---|---|
| 0 | Số nguyên 12 | Hộp số nguyên hoặc tagged value |
| 1 | Chuỗi "báo cáo" | Tham chiếu đến đối tượng chuỗi có sẵn |
| 2 | Giá trị true | Hộp logic hoặc immediate/tagged value |

Một vùng chứa tổng quát không nhất thiết tạo hộp cho tất cả phần tử. Một số loại vốn đã là tham chiếu; một số giá trị nhỏ có thể được mã hóa trực tiếp; một số runtime dùng một biểu diễn thống nhất.

### 5.2. Boxing có thể thay đổi identity và aliasing

Khi giá trị được đóng hộp thành đối tượng, runtime cần xác định identity có ý nghĩa hay không. Một lần boxing có thể tạo một đối tượng mới; lần boxing khác của cùng payload có thể tạo đối tượng khác. Một số runtime có thể cache hoặc dùng giá trị immediate nên không có đối tượng riêng theo cách người học tưởng tượng.

Do đó:

- Không mặc định hai hộp có cùng payload là cùng identity.
- Không mặc định so sánh tham chiếu giống so sánh giá trị.
- Không mặc định việc unbox rồi box lại giữ nguyên identity.
- Cần xem hợp đồng của mô hình cụ thể nếu identity quan sát được.

## 6. Các cách biểu diễn giá trị động

**Giá trị động (dynamic value)** là một giá trị mà kiểu cụ thể cần được xác định hoặc kiểm tra tại thời điểm chạy, thay vì được cố định hoàn toàn trong cách biểu diễn của vị trí lưu trữ.

Một runtime hỗ trợ giá trị động cần biết cách phân biệt các loại payload để thực hiện phép toán đúng. Có nhiều chiến lược.

### 6.1. Tagged union / tagged value

Một giá trị được biểu diễn bằng **tag** cho biết loại và **payload** chứa dữ liệu hoặc tham chiếu:

~~~text
DynamicValue:
    tag: INTEGER
    payload: 42
~~~

Ví dụ khác:

~~~text
{ tag: STRING, payload: reference_to_text }
{ tag: BOOLEAN, payload: true }
{ tag: OBJECT, payload: reference_to_object }
~~~

Khi thực hiện phép toán, runtime đọc tag để chọn quy tắc phù hợp. Với phép cộng, nó có thể cộng hai số, nối chuỗi hoặc báo lỗi nếu tổ hợp kiểu không được hỗ trợ.

~~~mermaid
flowchart TD
    A["Dynamic value"] --> B["Tag: loại dữ liệu"]
    A --> C["Payload: dữ liệu hoặc tham chiếu"]
    B --> D["Chọn quy tắc thao tác"]
    C --> E["Đọc dữ liệu theo tag"]
    D --> F["Thực hiện phép toán"]
    E --> F
~~~

Ưu điểm là cách diễn giải rõ ràng. Chi phí có thể gồm lưu tag, kiểm tra nhánh và bố trí payload đủ lớn hoặc đủ linh hoạt.

### 6.2. Biểu diễn đối tượng đồng nhất (uniform object representation)

Một hệ thống có thể biểu diễn hầu hết giá trị dưới dạng đối tượng tham chiếu chung. Mỗi đối tượng có thể mang header hoặc descriptor để runtime biết loại, kích thước và cách thao tác.

~~~text
reference -> object
              +----------------------+
              | type / object header |
              | payload              |
              +----------------------+
~~~

Với mô hình này, giá trị số hoặc logic có thể cần boxing thành đối tượng để phù hợp với giao diện tham chiếu. Lợi ích là runtime có một dạng tham chiếu thống nhất; đánh đổi là có thể phát sinh cấp phát, indirection và metadata.

### 6.3. Immediate values và tagged pointers

Một số runtime mã hóa một số loại giá trị trực tiếp trong word máy hoặc dùng một vài bit để phân biệt giá trị trực tiếp với con trỏ. Các giá trị nhỏ, null, boolean hoặc số nguyên trong một miền giới hạn có thể được biểu diễn mà không cần đối tượng heap riêng.

Khái niệm này thường được gọi là **immediate value** hoặc một dạng **tagged pointer/value**. Nó có thể giảm cấp phát, nhưng giới hạn miền giá trị và cách căn chỉnh/đọc con trỏ phụ thuộc kiến trúc, ABI và runtime.

### 6.4. NaN-boxing

Một số hệ thống tận dụng các mẫu bit đặc biệt trong định dạng số thực dấu phẩy động để mã hóa tag và payload của các loại giá trị khác. Một kỹ thuật được biết đến là **NaN-boxing**.

Đây là kỹ thuật triển khai chuyên biệt, phụ thuộc biểu diễn số thực, kiến trúc và quy ước runtime. Nó không phải đặc tính chung của mọi giá trị động và không nên được dùng như mô hình mặc định khi học runtime.

### 6.5. Handle hoặc bảng tham chiếu gián tiếp

Runtime có thể lưu một handle/index trong giá trị, rồi dùng handle để tra bảng chứa đối tượng hoặc metadata. Cách này tách giá trị quan sát được khỏi địa chỉ đối tượng thực tế, hữu ích trong một số môi trường quản lý bộ nhớ, di chuyển đối tượng hoặc cách ly.

Chi phí là thêm bước tra cứu và quản lý bảng/handle. Handle có thể cần generation/version để phát hiện handle cũ trỏ nhầm đối tượng đã được thu hồi và tái sử dụng.

### So sánh các chiến lược

| Chiến lược | Thành phần chính | Điểm thuận lợi | Đánh đổi |
|---|---|---|---|
| Tagged union/value | Tag + payload | Rõ loại, dễ kiểm tra | Tốn chỗ cho tag và nhánh kiểm tra |
| Uniform object | Tham chiếu đối tượng chung | Mô hình thao tác thống nhất | Có thể cần boxing, header và indirection |
| Immediate/tagged value | Tag và payload mã hóa trong word | Tránh hộp riêng cho giá trị phù hợp | Giới hạn miền biểu diễn, phụ thuộc kiến trúc |
| NaN-boxing | Bit pattern số thực dùng chung với tag | Có thể đóng gói nhiều loại trong một word | Phức tạp và phụ thuộc giả định về định dạng |
| Handle table | Handle/index + bảng tra | Tách định danh khỏi địa chỉ thực | Thêm lookup và quản lý vòng đời handle |

Không có chiến lược nào tốt nhất cho mọi runtime. Lựa chọn phụ thuộc số loại giá trị, kích thước payload, yêu cầu GC, kiến trúc, tốc độ truy cập và khả năng tương thích.

## 7. Dynamic typing và boxing không phải một khái niệm

Một chương trình hỗ trợ kiểu động không nhất thiết phải boxing mọi giá trị. Nó có thể dùng tagged value hoặc immediate representation. Ngược lại, một hệ thống có kiểu tĩnh vẫn có thể boxing một giá trị khi truyền qua API tổng quát, interface hoặc vùng chứa đối tượng.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Dynamic typing** | Kiểu của giá trị được xác định/kiểm tra như thế nào khi chạy? | Phép toán kiểm tra tag thực tế trước khi thực hiện |
| **Boxing** | Giá trị được chuyển sang dạng biểu diễn tổng quát ra sao? | Số nguyên được bọc thành đối tượng |
| **Unboxing** | Lấy lại dạng giá trị cụ thể như thế nào? | Đọc payload số nguyên từ hộp |
| **Type conversion** | Giá trị được chuyển sang miền/kiểu khác theo quy tắc nào? | Số nguyên thành số thực |
| **Type erasure** | Thông tin kiểu nào bị lược bỏ khỏi một phần biểu diễn khi chạy? | Một vùng chứa không giữ tham số kiểu cụ thể ở runtime |

Các khái niệm có thể kết hợp nhưng không thể thay thế nhau. Ví dụ, một API có kiểu tĩnh vẫn có thể boxing một giá trị để đưa vào vùng chứa đối tượng; một ngôn ngữ động có thể giữ số nguyên như immediate value và không tạo hộp.

## 8. Object header, metadata và payload

Trong mô hình đối tượng, một hộp có thể chứa nhiều thành phần hơn payload:

~~~text
+----------------------------------+
| Object header / type descriptor  |
| GC / runtime metadata (nếu cần)  |
| Payload                          |
| Padding / alignment (nếu cần)   |
+----------------------------------+
~~~

Header có thể hỗ trợ:

- Nhận diện loại đối tượng hoặc cấu trúc dữ liệu.
- Xác định kích thước hoặc descriptor để duyệt trường.
- Hỗ trợ garbage collector tìm tham chiếu.
- Lưu cờ trạng thái, hash, lock hoặc thông tin đồng bộ trong một số mô hình.
- Hỗ trợ runtime dispatch hoặc reflection.

Không phải mọi object header đều chứa tất cả các trường trên. Một số metadata nằm ngoài đối tượng trong bảng phụ trợ; một số runtime dùng pointer tagging hoặc handle. Kích thước header và layout là chi tiết triển khai.

### Alignment và padding

Đối tượng có thể cần căn chỉnh theo ranh giới byte/word để CPU và runtime truy cập phù hợp. Nếu payload nhỏ, phần header và padding có thể lớn hơn dữ liệu hữu ích. Vì vậy, boxing nhiều giá trị nhỏ có thể làm tăng mức dùng bộ nhớ đáng kể so với lưu trực tiếp trong một mảng đồng nhất.

## 9. Identity, giá trị và aliasing sau boxing

Khi một giá trị được chuyển thành đối tượng, cần xác định **so sánh bằng nhau** có nghĩa gì.

- **Value equality:** hai giá trị có cùng nội dung theo quy tắc kiểu.
- **Reference/identity equality:** hai tham chiếu có trỏ đến cùng một đối tượng hay không.
- **Structural equality:** hai cấu trúc có nội dung tương đương theo cách so sánh đệ quy.

Ví dụ khái niệm:

~~~text
a = box(42)
b = box(42)
~~~

Hai hộp có thể chứa cùng payload 42 nhưng là hai đối tượng khác nhau nếu mỗi lần boxing tạo một đối tượng mới. Một runtime có thể cache một số giá trị hoặc dùng immediate representation, khi đó mô hình identity có thể khác.

### 9.1. Aliasing và dữ liệu có thể thay đổi

Nếu hai tham chiếu cùng trỏ đến một hộp chứa đối tượng có thể thay đổi, sửa nội dung qua một tham chiếu có thể được nhìn thấy qua tham chiếu còn lại. Nếu hộp chứa giá trị bất biến hoặc payload được sao chép khi unbox, hành vi có thể khác.

Vì vậy, cần xem:

- Boxing tạo bản sao payload hay chỉ bọc tham chiếu?
- Unboxing trả bản sao hay tham chiếu?
- Payload có mutable không?
- Hai biến có thể alias cùng một hộp không?
- So sánh đang xét value equality hay identity?

Không nên suy ra từ từ “box” rằng payload luôn được sao chép sâu. Boxing thường mô tả chuyển đổi biểu diễn; chính sách sao chép và chia sẻ phụ thuộc kiểu dữ liệu và hợp đồng runtime.

## 10. Vòng đời và quản lý bộ nhớ của hộp

Nếu boxing tạo một đối tượng, đối tượng đó có vòng đời cần được quản lý. Một số môi trường yêu cầu giải phóng thủ công; một số dùng reference counting, tracing garbage collection, ownership hoặc vùng cấp phát.

### 10.1. Hộp được giữ sống như thế nào?

Trong mô hình garbage-collected, hộp còn sống khi có thể được truy cập từ các gốc (GC roots) hoặc tham chiếu còn được xem là reachable theo quy tắc collector. Gốc có thể bao gồm stack đang hoạt động, thanh ghi được runtime ghi nhận, biến toàn cục, handle hoặc cấu trúc runtime.

~~~mermaid
flowchart TD
    R["GC root / tham chiếu đang sống"] --> B["Hộp chứa giá trị"]
    B --> P["Payload"]
    B --> M["Metadata"]
    X["Không còn đường tham chiếu hợp lệ"] --> G["Có thể đủ điều kiện thu hồi"]
~~~

Sơ đồ chỉ mô tả nguyên tắc reachability. Thời điểm thu hồi thực tế do collector quyết định; “không còn tham chiếu” không nhất thiết có nghĩa bộ nhớ được giải phóng ngay.

### 10.2. Unboxing không tự động giải phóng hộp

Lấy payload ra không nhất thiết làm hộp biến mất. Hộp có thể còn được tham chiếu ở nơi khác hoặc được dùng lại. Ngược lại, nếu không còn đường truy cập nào sau khi unbox, hộp có thể trở thành đối tượng đủ điều kiện thu hồi trong runtime có GC.

### 10.3. Handle và moving garbage collector

Một collector có thể di chuyển đối tượng để giảm phân mảnh hoặc tối ưu bố trí. Nếu chương trình giữ địa chỉ thô, địa chỉ có thể trở nên lỗi thời sau khi di chuyển. Runtime có thể dùng handle, cập nhật tham chiếu hoặc quy tắc pinning để giữ tham chiếu hợp lệ.

Với một hộp được truy cập qua handle, cần tuân thủ hợp đồng của runtime thay vì giả định handle chính là địa chỉ cố định.

### 10.4. Rủi ro vòng đời

- Giữ hộp trong cache quá lâu làm tăng bộ nhớ sống.
- Đưa tham chiếu ra khỏi vùng quản lý rồi sử dụng sau khi đối tượng bị thu hồi.
- Dùng handle cũ sau khi slot đã được tái sử dụng.
- Gọi unbox trên tham chiếu không còn hợp lệ.
- Đóng gói một con trỏ đến dữ liệu có vòng đời ngắn rồi giữ hộp lâu hơn dữ liệu đó.

Boxing không loại bỏ trách nhiệm quản lý vòng đời của payload hoặc những đối tượng mà payload tham chiếu đến.

## 11. Chi phí hiệu năng và bộ nhớ

Boxing có thể làm tăng chi phí do:

1. Cấp phát một đối tượng hoặc cấu trúc bao quanh.
2. Ghi header, tag, metadata và padding.
3. Truy cập payload qua một bước gián tiếp.
4. Tăng áp lực lên allocator hoặc garbage collector.
5. Giảm locality khi nhiều hộp phân tán trong bộ nhớ.
6. Unboxing cần kiểm tra kiểu và có thể sao chép payload.

### 11.1. Ví dụ so sánh khái niệm

Giả sử cần lưu 1.000 số nguyên:

| Cách lưu | Cấu trúc khái niệm | Chi phí có thể có |
|---|---|---|
| Mảng số nguyên trực tiếp | Các payload nằm liên tục | Ít metadata cho mỗi phần tử, locality tốt |
| Mảng tham chiếu đến hộp | Mỗi phần tử giữ tham chiếu đến đối tượng hộp | Thêm đối tượng, header, pointer và truy cập gián tiếp |
| Mảng tagged value | Mỗi phần tử chứa tag và payload | Có chi phí tag nhưng có thể tránh đối tượng riêng |

Không thể đưa ra một hệ số chậm hơn cố định. Kết quả phụ thuộc kích thước word, layout, allocator, GC, cache CPU, số lần boxing, khả năng tối ưu và workload.

### 11.2. Boxing có thể bị tối ưu bỏ

Mã nguồn hoặc IR có thể thể hiện một phép boxing, nhưng mã cuối sau tối ưu không nhất thiết có cấp phát thực tế. Nếu hộp không thoát khỏi phạm vi, runtime có thể giữ payload ở thanh ghi hoặc thay bằng các trường riêng.

Vì vậy, khi benchmark:

- Kiểm tra mã thực thi hoặc profile nếu cần xác nhận cấp phát.
- Đo allocation rate và GC activity.
- So sánh cùng workload và cùng điều kiện tối ưu.
- Không kết luận chỉ từ việc thấy một thao tác box trong mã nguồn hoặc IR.

### 11.3. Boxing quá nhiều và áp lực GC

Nếu một vòng lặp tạo hộp mới cho từng giá trị nhỏ, số lượng đối tượng tạm có thể tăng nhanh. Điều này làm allocator và collector phải làm việc nhiều hơn, tăng độ trễ hoặc dao động thời gian phản hồi.

Các cách giảm chi phí có thể gồm:

- Dùng cấu trúc dữ liệu có kiểu đồng nhất khi phù hợp.
- Tránh chuyển qua lại giữa dạng trực tiếp và hộp ở vòng lặp nóng.
- Dùng buffer hoặc vùng lưu trữ tái sử dụng có ownership rõ.
- Giảm tạo đối tượng tạm trong đường xử lý thường xuyên.
- Đo để xác định tối ưu có thực sự cần thiết hay không.

Không nên loại bỏ boxing bằng mọi giá nếu việc dùng đối tượng chung giúp đơn giản hóa API, an toàn kiểu hoặc khả năng mở rộng đáng kể.

## 12. Ranh giới thường làm phát sinh boxing

Boxing thường xuất hiện khi một giá trị đi qua nơi yêu cầu dạng biểu diễn khác:

| Ranh giới | Nhu cầu | Điều cần kiểm tra |
|---|---|---|
| **Typed ↔ generic API** | API tổng quát cần giữ giá trị thuộc nhiều kiểu | Có boxing thật hay dùng specialization/tagged value? |
| **Giá trị ↔ object interface** | Interface chỉ nhận tham chiếu/đối tượng chung | Chuyển đổi có tạo hộp hoặc giữ tham chiếu không? |
| **Reflection/dynamic invocation** | Công cụ cần giữ giá trị cùng thông tin kiểu | Cách đóng gói và lỗi unbox được định nghĩa ra sao? |
| **Heterogeneous container** | Một vùng chứa nhận nhiều loại | Có hộp riêng, tag hoặc union không? |
| **Event/message boundary** | Payload cần dạng truyền nhận chung | Có serialize hay chỉ box trong cùng tiến trình? |
| **FFI/ABI boundary** | Hai thành phần dùng quy ước gọi và layout khác nhau | Có marshal/copy/convert/box không? |

### Boxing khác serialization

Đây là ranh giới rất quan trọng:

- **Boxing** chuyển đổi cách biểu diễn giá trị trong một runtime hoặc giao diện nội bộ; hộp thường vẫn là đối tượng/giá trị của cùng môi trường thực thi.
- **Serialization** chuyển dữ liệu thành định dạng có thể lưu hoặc truyền qua ranh giới, thường cần mã hóa và giải mã.

Một payload có thể được boxing rồi serialize, nhưng hai thao tác không đồng nghĩa. Một đối tượng hộp giữ con trỏ nội bộ thường không thể gửi nguyên trạng qua mạng như một định dạng bền vững.

### Boxing khác marshalling

**Marshalling** chuẩn bị dữ liệu qua ranh giới thành phần/process/ABI, có thể gồm chuyển đổi layout, sao chép, quản lý ownership và xử lý encoding. Boxing có thể là một bước trong quy trình marshalling, nhưng không bao quát toàn bộ công việc đó.

## 13. An toàn kiểu và kiểm tra giá trị động

Khi một ô dữ liệu có thể chứa nhiều loại, runtime phải tránh diễn giải payload theo loại sai.

### 13.1. Kiểm tra tag trước thao tác

Ví dụ, một phép cộng động có thể thực hiện:

~~~text
dynamic_add(left, right):
    nếu left.tag == INTEGER và right.tag == INTEGER:
        trả về tagged_integer(left.value + right.value)

    nếu left.tag == STRING và right.tag == STRING:
        trả về tagged_string(concatenate(left.value, right.value))

    báo lỗi "không hỗ trợ phép cộng cho hai loại này"
~~~

Đây là một chính sách minh họa. Một runtime có thể cho phép chuyển kiểu ngầm, nối chuỗi với số hoặc áp dụng quy tắc khác. Điều quan trọng là quy tắc phải rõ và được kiểm tra trước khi đọc payload theo layout cụ thể.

### 13.2. Type confusion

Nếu runtime tin một tag sai hoặc đọc payload theo cấu trúc không tương thích, có thể xảy ra **type confusion**: dữ liệu bị diễn giải như một loại khác. Tùy môi trường, hậu quả có thể là lỗi logic, truy cập bộ nhớ không hợp lệ hoặc lỗ hổng an toàn.

Biện pháp:

- Xác thực tag/descriptor trước khi unbox.
- Kiểm tra giới hạn và tính hợp lệ của payload.
- Không dùng dữ liệu đầu vào chưa xác thực làm con trỏ hoặc handle tùy ý.
- Kiểm tra version/layout ở ranh giới module hoặc tiến trình.
- Giữ invariant giữa tag và payload khi tạo/cập nhật giá trị.

### 13.3. Null, optional và giá trị thiếu

Một runtime có thể có nhiều khái niệm khác nhau:

- Không có tham chiếu (null).
- Không có giá trị (none/absent).
- Giá trị chưa được khởi tạo.
- Giá trị động mang tag lỗi hoặc trạng thái chưa xác định.

Không nên gộp tất cả thành một giá trị rỗng. Nếu một ô có thể là null hoặc chứa số, thao tác unbox cần xác định rõ điều gì xảy ra khi gặp null. Nếu có optional wrapper, cần kiểm tra trạng thái có giá trị trước khi đọc payload.

## 14. Giá trị động trong interpreter và VM

Một interpreter có thể dùng một cấu trúc Value tổng quát để đại diện cho dữ liệu mà chương trình đang xử lý:

~~~text
Value:
    tag
    payload

tag có thể là:
    INTEGER
    FLOAT
    BOOLEAN
    STRING
    OBJECT
    NULL
~~~

Khi VM thực hiện ADD, nó đọc tag của hai toán hạng để chọn quy tắc. Khi thực hiện LOAD, STORE, CALL hoặc RETURN, nó phải duy trì cùng quy ước biểu diễn để giá trị không bị diễn giải sai.

~~~mermaid
flowchart TD
    A["Bytecode: ADD"] --> B["Lấy hai Value"]
    B --> C["Đọc tag trái và phải"]
    C --> D{"Cặp tag được hỗ trợ?"}
    D -->|Có| E["Áp dụng ngữ nghĩa phép cộng"]
    D -->|Không| F["Tạo lỗi runtime"]
    E --> G["Tạo Value kết quả"]
    F --> H["Truyền lỗi theo quy tắc VM"]
~~~

Một VM có thể dùng tagged union, boxed object, thanh ghi ảo hoặc một chiến lược khác. Không nên mặc định mọi interpreter đều tạo heap object cho mỗi giá trị. Nhiều VM giữ số và boolean trực tiếp trong cấu trúc giá trị, còn chỉ dùng tham chiếu cho chuỗi/đối tượng.

### 14.1. Generic execution và specialization

Một runtime có thể ban đầu xử lý giá trị tổng quát bằng tag, sau đó tối ưu đường chạy thường xuyên khi biết kiểu thực tế. Ví dụ, nếu một vị trí liên tục nhận số nguyên, runtime có thể tạo đường xử lý chuyên biệt để giảm kiểm tra kiểu hoặc boxing.

Specialization cần bảo đảm hành vi đúng khi đầu vào đổi loại. Runtime có thể kiểm tra giả định, quay về đường tổng quát hoặc biên dịch lại. Đây là lựa chọn tối ưu động, không phải điều kiện bắt buộc để có giá trị động.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Mọi runtime đều boxing tất cả giá trị.” | Nhiều runtime lưu giá trị trực tiếp hoặc dùng tagged representation. |
| “Boxing luôn tạo một đối tượng heap.” | Tối ưu có thể loại cấp phát, dùng stack hoặc biểu diễn immediate. |
| “Unboxing chính là ép kiểu.” | Unboxing lấy payload từ biểu diễn hộp; conversion thay đổi kiểu/miền giá trị theo quy tắc riêng. |
| “Ngôn ngữ động luôn boxing.” | Dynamic value có thể dùng tag và payload trực tiếp trong một word hoặc cấu trúc chung. |
| “Ngôn ngữ tĩnh không bao giờ boxing.” | Giá trị có kiểu tĩnh vẫn có thể cần dạng tổng quát tại API hoặc ranh giới object. |
| “Hai hộp có cùng payload thì cùng identity.” | Chúng có thể là hai đối tượng khác nhau; cần phân biệt value equality và reference identity. |
| “Unbox xong hộp tự bị giải phóng.” | Hộp có thể còn được tham chiếu hoặc chỉ đủ điều kiện thu hồi sau này. |
| “Boxing luôn sao chép sâu dữ liệu.” | Nó có thể chỉ bọc tham chiếu hoặc sao chép payload tùy hợp đồng. |
| “Boxing và serialization là một.” | Boxing đổi biểu diễn trong runtime; serialization tạo định dạng lưu/truyền. |
| “Tagged value và boxed object là cùng một cách.” | Tagged value có thể lưu tag và payload trực tiếp; boxed object thường là một thực thể tham chiếu. |
| “Tăng số lần boxing luôn làm chương trình chậm theo một hệ số cố định.” | Chi phí phụ thuộc cấp phát thực tế, tối ưu, cache, GC và workload. |

## 16. Bài tập vận dụng

### Bài 1 — Phân biệt các biểu diễn

Một hệ thống có ba cách lưu:

- A: số nguyên nằm trực tiếp trong một ô máy.
- B: biến giữ tham chiếu đến đối tượng có header và payload số nguyên.
- C: một word chứa tag INTEGER và payload 42.

Hãy phân loại A, B, C theo dạng trực tiếp, boxed object và tagged value. Cách nào nhất thiết cần một đối tượng heap riêng? Giải thích vì sao không thể kết luận chỉ từ việc có tag.

**Đáp án định hướng:** A là dạng trực tiếp; B là đối tượng hộp nếu đối tượng đó được tạo để bọc số; C là tagged value. B có thể được triển khai trên heap trong mô hình thông thường nhưng tối ưu có thể thay đổi vị trí; C không nhất thiết có đối tượng riêng.

### Bài 2 — Boxing và conversion

Một giá trị số nguyên 42 được đóng hộp. Sau đó hệ thống cần dùng nó như số thực.

1. Bước nào là boxing?
2. Bước nào là unboxing?
3. Bước nào là conversion?
4. Nếu số nguyên quá lớn để biểu diễn chính xác trong định dạng số thực, cần xác định quy tắc nào?

**Đáp án định hướng:** Chuyển số nguyên sang hộp là boxing; lấy payload số nguyên ra là unboxing; chuyển payload sang số thực là conversion. Phải xác định làm tròn, tràn hoặc mất chính xác theo ngữ nghĩa được chọn.

### Bài 3 — Đọc giá trị động

Cho hai giá trị:

~~~text
left  = { tag: INTEGER, payload: 8 }
right = { tag: STRING, payload: "8" }
~~~

Hãy đề xuất cách một runtime xử lý phép cộng. Nêu ít nhất hai chính sách hợp lệ có thể được thiết kế, và giải thích vì sao không nên tự giả định runtime sẽ chuyển chuỗi thành số.

### Bài 4 — Phân tích identity và aliasing

Một lần thực thi tạo hai hộp từ cùng giá trị 100. Hãy nêu trường hợp hai hộp:

- Có cùng payload nhưng khác identity.
- Là cùng một đối tượng do cache/tái sử dụng.
- Chứa tham chiếu đến cùng đối tượng có thể thay đổi.

Giải thích cách phân biệt value equality với reference identity.

### Bài 5 — Chi phí bộ nhớ

Một vùng chứa lưu 10.000 số nguyên. So sánh:

- Mảng số nguyên trực tiếp, mỗi phần tử dùng 8 byte.
- Mảng tham chiếu, mỗi tham chiếu dùng 8 byte, mỗi hộp có header 16 byte và payload 8 byte.

Bỏ qua padding, allocator metadata và căn chỉnh bổ sung, hãy tính dung lượng danh nghĩa của phần tử và hộp trong phương án thứ hai so với phương án thứ nhất.

**Đáp án kiểm tra:** Mảng trực tiếp cần 80.000 byte. Phương án hộp cần 80.000 byte cho tham chiếu và 240.000 byte cho các hộp, tổng 320.000 byte, gấp 4 lần theo giả định. Đây là phép tính mô hình, không dự đoán mọi runtime thực tế.

### Bài 6 — Chẩn đoán lỗi unboxing

Một vùng chứa động trả về giá trị có tag STRING, nhưng caller cố unbox như INTEGER. Hãy xác định:

1. Vì sao lỗi xảy ra?
2. Runtime cần kiểm tra điều gì trước khi đọc payload?
3. Thông báo lỗi nên cung cấp thông tin nào?
4. Vì sao không nên đọc payload theo layout số nguyên chỉ vì caller mong đợi số nguyên?

## 17. Checklist khảo sát boxing và giá trị động

Khi gặp một runtime, VM hoặc API tổng quát, hãy hỏi:

1. **Giá trị được biểu diễn ra sao?** Payload trực tiếp, tham chiếu, tag, union hay handle?
2. **Khi nào cần boxing?** Ranh giới API, vùng chứa, reflection, event hay giao tiếp?
3. **Boxing có tạo cấp phát thật không?** Có thể được tối ưu, stack-allocate hoặc thay bằng immediate value không?
4. **Unboxing kiểm tra gì?** Tag, kiểu, null, version, layout và vòng đời?
5. **Unboxing có sao chép không?** Kết quả là giá trị mới hay tham chiếu đến dữ liệu bên trong?
6. **Identity được định nghĩa thế nào?** Hai hộp cùng payload có thể là cùng đối tượng không?
7. **Ai quản lý vòng đời?** GC roots, ownership, reference count, handle hoặc cleanup?
8. **Giá trị động được mã hóa thế nào?** Tagged union, object model, immediate value, NaN-boxing hay handle table?
9. **Chi phí nằm ở đâu?** Allocation, header, indirection, type check, GC và cache locality?
10. **Ranh giới có thực sự là boxing?** Hay đó là conversion, serialization hoặc marshalling?
11. **Dữ liệu có đáng tin cậy không?** Có xác thực tag và payload trước khi thao tác không?
12. **Có bằng chứng runtime nào?** Allocation profile, GC metrics, trace và mã thực thi sau tối ưu cho thấy gì?

Boxing và unboxing là những cách chuyển đổi giữa biểu diễn cụ thể và biểu diễn tổng quát; giá trị động là một vấn đề rộng hơn về cách runtime nhận diện và thao tác nhiều loại dữ liệu. Khi tách rõ **payload, tag, tham chiếu, identity, vòng đời và ranh giới chuyển đổi**, ta có thể hiểu chi phí và hành vi của các hệ thống khác nhau mà không mặc định chúng dùng chung một ngôn ngữ hoặc một chiến lược lưu trữ.
