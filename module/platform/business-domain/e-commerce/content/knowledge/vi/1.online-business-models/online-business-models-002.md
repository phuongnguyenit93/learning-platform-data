# Xác định bên bán, bên thu tiền và bên chịu trách nhiệm với khách

> **Trọng tâm:** Một giao diện thanh toán duy nhất không có nghĩa là mọi món hàng đều do cùng một bên bán. **Nguyên tắc cốt lõi:** Xác định riêng chủ thể cam kết bán, chủ thể tiếp nhận hoặc quản lý khoản thu và đầu mối giải quyết quyền lợi khách hàng cho từng dòng đơn hàng; không suy vai trò này từ vai trò kia.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập bản đồ vai trò cho một giao dịch bán lẻ trực tiếp hoặc giao dịch trên sàn nhiều nhà bán.
- Phân biệt người bán với sàn, đơn vị xử lý thanh toán, đơn vị giao hàng và đầu mối chăm sóc khách hàng.
- Gắn đúng bên chịu trách nhiệm với giá phải trả, ưu đãi, giữ tồn kho, giao hàng, hủy, trả hàng và hoàn tiền ở cấp dòng đơn.
- Viết quy tắc nghiệp vụ và tiêu chí nghiệm thu để không bỏ rơi yêu cầu của khách khi nhiều bên cùng tham gia.

## 1. Bối cảnh và phạm vi bài học

Bài học tập trung vào thiết kế nghiệp vụ. Các vai trò dưới đây là cách phân tích hệ thống, không phải kết luận về tư cách pháp lý, nghĩa vụ thuế hoặc thời điểm ghi nhận doanh thu. Dự án phải xác nhận những nội dung đó theo hợp đồng, chính sách và quy định thực tế trước khi đưa vào vận hành.

## 2. Tách ba câu hỏi thường bị gộp làm một

### 2.1. Bên bán: ai cam kết cung cấp hàng hóa cho khách?

Bên bán là chủ thể được xác định trong giao dịch để cam kết về mặt hàng, số lượng, giá bán và điều kiện bán đã được khách chấp nhận. Không suy ra bên bán chỉ từ logo trên website, người đang giữ hàng hoặc tài khoản nhận tiền.

Một dòng đơn cần trả lời được:

- Khách đang mua của tổ chức hoặc nhà bán nào?
- Nhà bán nào chấp nhận giá, ưu đãi và số lượng của dòng này?
- Cam kết được chốt ở sự kiện nào: đặt đơn thành công, xác nhận của nhà bán hay điều kiện khác?
- Nếu không giao được hàng, ai phải đưa ra phương án xử lý theo chính sách giao dịch?

Nhà cung cấp gửi hàng thẳng cho khách có thể chỉ là bên thực hiện giao hàng thay cho cửa hàng. Ngược lại, một sàn đứng ở trung tâm giao diện vẫn có thể không phải bên bán của từng dòng hàng. Phải tra mô hình thực tế thay vì áp một kết luận cho mọi mô hình.

### 2.2. Bên thu tiền: ai đang tham gia vào khoản thu nào?

Cụm từ “bên thu tiền” rất dễ gây nhầm. BA nên tách ít nhất các thành phần sau:

| Thành phần | Câu hỏi cần làm rõ | Ví dụ trong một mô hình giả định |
| :--- | :--- | :--- |
| Chủ thể tổ chức thu hộ | Ai đứng ra điều phối việc thu tiền cho giao dịch? | Sàn tổ chức thu hộ cho các nhà bán |
| Bên tiếp nhận khoản thanh toán | Tiền được ghi nhận vào tài khoản hoặc cơ chế tiếp nhận nào? | Tài khoản thanh toán được cấu hình cho sàn |
| Đơn vị xử lý thanh toán | Ai xử lý giao dịch, gửi kết quả và hỗ trợ thao tác hoàn? | Nhà cung cấp dịch vụ thanh toán |
| Bên được hưởng khoản tiền sau phân bổ | Sau phí, hoàn và các điều kiện đã thỏa thuận, khoản nào thuộc về ai? | Nhà bán, bên vận chuyển, sàn |
| Bên được phép khởi tạo lệnh hoàn | Hệ thống hoặc bộ phận nào có quyền yêu cầu hoàn? | Bộ phận vận hành sàn sau khi yêu cầu được duyệt |

Các vai trò này có thể thuộc cùng một tổ chức, nhưng cũng có thể tách rời. Không dùng một trường `collector` để thay cho toàn bộ vòng đời của tiền nếu thực tế có nhiều bước và nhiều chủ thể.

“Khách đã trả tiền”, “hệ thống đã xác nhận thu”, “tiền đã phân bổ cho nhà bán” và “khách đã nhận lại tiền hoàn” là các mốc khác nhau. Chỉ đánh dấu từng mốc khi có bằng chứng tương ứng.

### 2.3. Bên chịu trách nhiệm với khách: trách nhiệm nào, ở thời điểm nào?

Không nên chỉ ghi một tên chung chung rồi coi mọi trách nhiệm đã rõ. Cần phân biệt:

- **Đầu mối tiếp nhận:** khách gửi yêu cầu ở đâu và nhận mã theo dõi từ ai?
- **Bên quyết định nghiệp vụ:** ai được duyệt hủy, xác nhận hàng lỗi hoặc chấp thuận số tiền hoàn?
- **Bên thực hiện:** ai lấy hàng trả, khởi tạo hoàn tiền hoặc giao lại hàng?
- **Bên theo dõi đến khi đóng yêu cầu:** ai phải cập nhật cho khách và xử lý khi bên thực hiện bị chậm?

Bốn vai trò có thể khác nhau. Khách không cần biết quy trình nội bộ phức tạp đến mức nào, nhưng cần một đầu mối có thể theo dõi vụ việc đến kết quả cuối cùng.

Ví dụ, sàn nhận yêu cầu trả hàng, nhà bán thẩm định điều kiện trả, đơn vị vận chuyển nhận hàng và sàn khởi tạo hoàn qua dịch vụ thanh toán. Không bên nào được coi “đã chuyển tiếp” là “khách đã được giải quyết”.

## 3. Nhận diện vai trò theo mô hình giao dịch

| Mô hình giả định | Bên bán cần xác nhận | Thu tiền | Điểm cần làm rõ với khách |
| :--- | :--- | :--- | :--- |
| Website bán lẻ trực tiếp | Cửa hàng đứng tên giao dịch | Cửa hàng tổ chức thu qua đơn vị thanh toán hoặc phương thức khác | Đầu mối xử lý đơn, đổi trả và hoàn tiền của cửa hàng |
| Sàn nhiều nhà bán, thanh toán tập trung | Nhà bán của từng dòng hàng | Sàn tổ chức thu hộ theo cơ chế đã xác nhận | Một đơn có nhiều người bán; chính sách và yêu cầu có thể tách theo dòng |
| Sàn nhiều nhà bán, thanh toán riêng | Nhà bán của từng giao dịch con | Mỗi nhà bán tổ chức thu phần của mình | Khách có thể có nhiều giao dịch thanh toán và nhiều trạng thái độc lập |
| Cửa hàng nhận đơn, nhà cung cấp giao thẳng | Không suy từ người đóng gói; xác nhận chủ thể cam kết bán | Theo cấu hình bán hàng thực tế | Ai chịu trách nhiệm nếu nhà cung cấp giao chậm hoặc thiếu hàng |
| Thu tiền khi giao hàng | Bên bán không tự động đổi thành đơn vị vận chuyển | Đơn vị vận chuyển có thể thu hộ | Bằng chứng đã thu, bàn giao tiền và xử lý hoàn là ba việc riêng |

Bảng này là mẫu phân tích, không phải quy định mặc định cho mọi doanh nghiệp. Cùng một sàn có thể vừa bán hàng của mình, vừa kết nối nhà bán bên ngoài. Khi đó, vai trò phải gắn ở cấp dòng đơn thay vì chỉ gắn ở cấp website.

## 4. Đơn tổng, giao dịch con và dòng đơn hàng

Một đơn tổng phục vụ trải nghiệm mua sắm. Bên trong có thể có nhiều nhóm thực hiện và nhiều chủ thể bán. Mỗi cách tách phục vụ một mục đích khác nhau:

- **Nhóm theo bên bán:** phục vụ xác định cam kết, xử lý yêu cầu và phân bổ khoản thu.
- **Nhóm theo kho hoặc đơn vị thực hiện:** phục vụ giữ hàng, đóng gói và giao hàng.
- **Nhóm theo thanh toán:** phục vụ đối chiếu giao dịch thu, hủy thu hoặc hoàn tiền.
- **Nhóm theo yêu cầu hậu mãi:** phục vụ trả một phần, đổi hàng và giải quyết tranh chấp.

Một nhà bán có hai kho không nhất thiết trở thành hai bên bán. Một thanh toán cho hai nhà bán không biến hai nhà bán thành một. Không dùng mã kiện hàng thay cho mã người bán hoặc mã thanh toán thay cho mã hợp đồng bán.

### Thông tin cần giữ tại thời điểm chốt đơn

| Nhóm thông tin | Nội dung nghiệp vụ tối thiểu | Lý do cần giữ |
| :--- | :--- | :--- |
| Định danh giao dịch | Mã đơn tổng, mã nhóm bán, mã dòng đơn | Truy vết đúng phần giao dịch bị ảnh hưởng |
| Bên bán | Mã và tên hiển thị của chủ thể bán đã xác nhận | Không bị thay đổi theo cấu hình hiện tại của sản phẩm |
| Giá và ưu đãi | Giá gốc, số lượng, giảm giá phân bổ, giá phải trả của dòng | Xác định nghĩa vụ thanh toán và tiền hoàn của đúng phần hàng |
| Điều kiện bán | Chính sách, phiên bản và thời điểm áp dụng | Tránh áp chính sách mới hồi tố cho đơn cũ |
| Tồn kho | Bên cam kết tồn, lượng giữ và mã giữ chỗ | Xử lý cạnh tranh mua sản phẩm cuối |
| Thanh toán | Mã giao dịch thu, số tiền phân bổ cho dòng, các lần hoàn | Không hoàn trùng hoặc vượt phần tiền hợp lệ |
| Trách nhiệm | Đầu mối khách hàng, bên duyệt, bên thực hiện theo loại yêu cầu | Không chuyển vòng quanh giữa sàn, nhà bán và vận chuyển |

Đây là yêu cầu thông tin để BA mô tả; không bắt buộc mọi dự án dùng đúng tên trường hay cùng một bảng dữ liệu. Các thông tin đã chốt phải có khả năng truy nguyên ngay cả khi nhà bán đổi tên hoặc sản phẩm chuyển sang nhà bán khác.

## 5. Lập ma trận trách nhiệm theo sự kiện

Đừng chỉ hỏi “Ai chịu trách nhiệm đơn này?”. Hãy hỏi “Ai có quyền quyết định và ai thực hiện khi sự kiện này xảy ra?”. Dưới đây là ma trận cho một **mô hình giả định**: sàn thu hộ, nhà bán là bên bán của từng dòng, sàn là đầu mối chăm sóc khách hàng.

| Sự kiện | Bên quyết định hoặc xác nhận nghiệp vụ | Bên thực hiện | Bằng chứng để cập nhật cho khách |
| :--- | :--- | :--- | :--- |
| Chốt giá và ưu đãi | Cơ chế giá đã được nhà bán và sàn phê duyệt trong phạm vi của mỗi bên | Hệ thống đặt hàng | Bản chốt giá và ưu đãi ở từng dòng |
| Giữ sản phẩm cuối | Chủ thể quản lý tồn có thẩm quyền | Hệ thống tồn kho được chỉ định | Kết quả giữ chỗ thành công hoặc từ chối |
| Xác nhận thu tiền | Cơ chế thanh toán của sàn | Đơn vị xử lý thanh toán và hệ thống đối chiếu | Mã giao dịch, số tiền, kết quả hợp lệ |
| Duyệt hủy một dòng | Bên được chính sách trao quyền ở trạng thái đó | Hệ thống đơn hàng, tồn kho và thanh toán | Kết quả hủy, giải phóng giữ chỗ, yêu cầu hoàn nếu cần |
| Chấp nhận trả hàng | Bên thẩm định theo chính sách bán | Nhà bán hoặc bộ phận được ủy quyền | Kết quả thẩm định, số lượng được nhận trả |
| Chốt số tiền hoàn | Bên được phân quyền theo chính sách hoàn | Hệ thống tính hoàn | Bảng tính theo dòng và lịch sử hoàn |
| Thực hiện hoàn tiền | Bộ phận có quyền yêu cầu hoàn | Dịch vụ thanh toán tương ứng | Mã hoàn và kết quả xác nhận hoàn |
| Đóng yêu cầu của khách | Đầu mối chăm sóc khách hàng | Hệ thống theo dõi yêu cầu | Đủ kết quả và bằng chứng theo loại yêu cầu |

Mỗi ô “được chính sách trao quyền” phải được thay bằng tên vai trò cụ thể khi làm dự án. Không để chúng thành khoảng trống trong tài liệu nghiệm thu. Khi hai bên bất đồng, cần quy tắc chuyển cấp: bên nhận xử lý, thời hạn nội bộ đã thống nhất và điều kiện phản hồi cho khách.

Sơ đồ sau minh họa một yêu cầu trả hàng có hoàn tiền trong mô hình này. Đường đi qua nhiều bên không làm thay đổi đầu mối theo dõi là sàn; kết quả mới của cùng mã hoàn không được coi là lệnh hoàn mới.

```mermaid
flowchart TD
    A["Khách gửi yêu cầu trả hàng"] --> B["Sàn ghi nhận mã yêu cầu, dòng và số lượng"]
    B --> C["Nhà bán thẩm định theo chính sách đã chốt"]
    C --> D{"Đủ điều kiện trả?"}
    D -->|Không| E["Sàn phản hồi lý do và hướng xử lý cho khách"]
    D -->|Có| F["Vận hành sàn đối chiếu và chốt khoản hoàn"]
    F --> G["Đơn vị thanh toán thực hiện theo mã hoàn duy nhất"]
    G --> H{"Đã có xác nhận hoàn thành hợp lệ?"}
    H -->|Chưa hoặc lỗi| I["Sàn giữ vụ việc mở, theo dõi và xử lý vướng mắc"]
    I -->|Kết quả mới của cùng mã hoàn| H
    H -->|Có| J["Sàn ghi nhận đã hoàn, kiểm tra điều kiện đóng vụ việc"]
```

Nhánh chưa có kết quả không quay lại tạo khoản hoàn mới. Nếu kết quả cho biết hoàn thất bại, bên vận hành xử lý theo quy tắc đã thống nhất, giữ liên kết với nghĩa vụ hoàn cũ và tiếp tục kiểm soát tổng tiền; không tự kết luận khách đã nhận tiền.

## 6. Ví dụ hoàn chỉnh: một giỏ hàng, hai bên bán, một lần thanh toán

### 6.1. Bối cảnh và quy tắc đã thống nhất

Sàn **Chợ Mây** bán hàng của nhiều nhà bán. Trong tình huống giả định này:

- **Sen Áo** là bên bán áo; **Gốm Nhà** là bên bán bộ trà.
- Chợ Mây là đầu mối tiếp nhận yêu cầu và tổ chức thu hộ qua một dịch vụ thanh toán.
- Mỗi nhà bán chịu trách nhiệm xác nhận khả năng cung cấp; **Nhân viên hậu mãi** của nhà bán được phân quyền thẩm định yêu cầu trả hàng của mình. **Nhân viên chăm sóc khách hàng Chợ Mây** giữ đầu mối theo dõi; **Điều phối hoàn tiền Chợ Mây** được khởi tạo hoàn sau khi được duyệt. Đây là phân quyền cụ thể của tình huống, không phải quyền mặc định cho mọi sàn.
- Giảm giá do từng nhà bán tài trợ, chốt theo đơn vị hàng; không phụ thuộc ngưỡng giá trị đơn và không bị thu hồi khi trả bớt hàng.
- Phí giao hàng được tách theo nhóm bán. Trong nhánh trả một chiếc áo dưới đây, phí giao áo không được hoàn vì chiếc còn lại đã được giao theo thỏa thuận của tình huống.
- Chỉ nhận trả tối đa số lượng đã giao, chưa trả; tổng hoàn không vượt phần tiền được phép hoàn của các thành phần liên quan. Khi xét yêu cầu mới, phải tính cả lượng và tiền đã được dành cho những yêu cầu trả hoặc hoàn đang xử lý, không chỉ các lần đã hoàn tất.

Các giả định trên cần được thể hiện trong dữ liệu và chính sách, không chỉ nằm trong suy nghĩ của người viết yêu cầu.

### 6.2. Bản chốt đơn O-104

Đơn vị tiền trong toàn bộ ví dụ là đồng.

| Dòng | Bên bán | Hàng và số lượng | Tiền hàng trước giảm | Giảm giá | Tiền hàng khách trả | Phí giao | Tổng phân bổ |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Sen Áo | Áo xanh, 2 chiếc × 300.000 | 600.000 | 60.000 | 540.000 | 30.000 | 570.000 |
| L2 | Gốm Nhà | Bộ trà, 1 bộ × 400.000 | 400.000 | 40.000 | 360.000 | 20.000 | 380.000 |
| **Tổng** | **Hai bên bán** | | **1.000.000** | **100.000** | **900.000** | **50.000** | **950.000** |

Chợ Mây tiếp nhận một thanh toán 950.000. Bản phân bổ ghi 570.000 cho phần giao dịch liên quan đến L1 và 380.000 cho phần liên quan đến L2. Đây là phân bổ **khoản khách trả**, không phải kết luận về khoản thực nhận của từng nhà bán sau phí hoặc về doanh thu kế toán.

### 6.3. Dòng xử lý đầu-cuối

1. Khách xem bên bán và điều kiện của từng dòng trước khi xác nhận mua.
2. Hệ thống chốt giá, lượng hàng và ưu đãi; tạo giữ chỗ 2 áo cho L1, 1 bộ trà cho L2 theo nguồn tồn được chỉ định.
3. Khách thanh toán 950.000. Hệ thống chỉ xác nhận đã thu khi đối chiếu đúng giao dịch, số tiền và trạng thái.
4. Hai nhà bán thực hiện phần đơn của mình. Khách có thể theo dõi hai tiến độ giao hàng dù chỉ có một mã đơn tổng.
5. Khách đã nhận đủ hàng nhưng yêu cầu trả 1 chiếc áo. Sàn tạo yêu cầu R-104 gắn với L1, số lượng 1; không mở trả L2.
6. Sen Áo xác nhận điều kiện trả phù hợp với chính sách giả định. Giá thực trả một chiếc áo là `(600.000 − 60.000) / 2 = 270.000`.
7. Khoản hoàn được duyệt là 270.000; không hoàn phí giao áo 30.000 theo giả định đã nêu. Phần giao dịch áo còn lại sau hoàn là `570.000 − 270.000 = 300.000`, gồm 270.000 cho chiếc giữ lại và 30.000 phí giao.
8. Sàn khởi tạo hoàn 270.000 qua đúng giao dịch thanh toán. Trong lúc chưa có kết quả cuối, khách thấy trạng thái “Đang hoàn tiền”, không phải “Đã hoàn”.
9. Khi có xác nhận hoàn thành, yêu cầu cập nhật “Đã hoàn 270.000”; L1 ghi đã trả 1/2 chiếc, L2 vẫn hoàn tất bình thường. Tổng khoản thu sau hoàn của đơn là `950.000 − 270.000 = 680.000`.

### 6.4. Sản phẩm BA cần bàn giao

**Bảng quyền quyết định của R-104:**

| Nội dung | Kết quả phải lưu |
| :--- | :--- |
| Phạm vi | L1, 1 chiếc áo; không phải toàn bộ O-104 |
| Bên bán | Sen Áo theo bản chốt đơn |
| Đầu mối cho khách | Chợ Mây, mã theo dõi R-104 |
| Bên thẩm định | Nhân viên hậu mãi Sen Áo được phân quyền cho yêu cầu trả áo |
| Công thức hoàn | 270.000 tiền hàng, 0 phí giao trong nhánh này |
| Bên khởi tạo hoàn | Điều phối hoàn tiền Chợ Mây, sau phê duyệt hợp lệ |
| Giao dịch liên quan | Giao dịch thu 950.000 và mã hoàn riêng của R-104 |
| Điều kiện đóng | Kết quả trả hàng và hoàn tiền đã đạt điều kiện kết thúc, có bằng chứng |

**Ba quyết định thiết kế quan trọng:**

- Giữ bên bán theo dòng giúp việc trả áo không kéo Gốm Nhà vào một nghĩa vụ không thuộc phần giao dịch của họ.
- Phân bổ giảm giá tại thời điểm chốt giúp xác định tiền hoàn 270.000 thay vì hoàn nhầm giá niêm yết 300.000.
- Tách duyệt hoàn khỏi hoàn thành giúp sàn không báo sai cho khách khi dịch vụ thanh toán đang xử lý hoặc gặp lỗi.

### 6.5. Nhánh ngoại lệ: khách gửi lại cùng yêu cầu

Khách bấm gửi lại R-104 do giao diện bị gián đoạn. Hệ thống phải nhận diện cùng ý định trả 1 chiếc áo và trả lại mã yêu cầu đang có, không tạo thêm lần hoàn 270.000.

Nếu khách thực sự muốn trả tiếp chiếc áo thứ hai, đó là yêu cầu mới có xác nhận phạm vi riêng. Hệ thống kiểm tra lượng còn có thể trả và phần tiền còn có thể hoàn. Không được dùng cùng mã yêu cầu cũ rồi tự tăng số lượng hoặc tự động hoàn toàn bộ đơn tổng.

Nếu R-104 đang giữ phạm vi 1 chiếc áo và 270.000 tiền hoàn, một yêu cầu mới không được tiếp tục chiếm đúng phần đó chỉ vì khoản hoàn chưa thành công. Có thể xét chiếc áo còn lại theo chính sách, nhưng tổng phần đã hoàn tất và đang xử lý phải nằm trong lượng cùng số tiền hợp lệ của L1; khi từ chối hoặc kết thúc không thực hiện, chỉ giải phóng phần giữ tương ứng theo kết quả đã xác nhận.

## 7. Ba điểm biên phải đặt đúng chủ thể xử lý

### 7.1. Hai khách cùng mua sản phẩm cuối

Một sản phẩm xuất hiện trong danh mục của sàn nhưng lượng có thể bán thuộc nguồn tồn của nhà bán. Nếu còn 1 đơn vị và hai khách cùng đặt, phải xác định hệ thống nào có quyền chốt giữ chỗ.

Yêu cầu nghiệp vụ cần nêu rõ: chỉ một yêu cầu được giữ 1 đơn vị; yêu cầu còn lại nhận kết quả không đủ hàng theo chính sách. Không xác nhận cả hai đơn chỉ vì cả hai lần xem trang đều hiển thị “Còn hàng”. Nếu đã phát sinh khoản thu cho yêu cầu không được cấp hàng, đầu mối khách hàng phải theo dõi việc xử lý khoản thu và thông báo phương án, không chuyển khách tự đi tìm nhà bán hoặc ngân hàng.

### 7.2. Khách hủy một dòng khi thanh toán hoặc giao hàng đang thay đổi

Quyền hủy phụ thuộc trạng thái của đúng dòng. Phải chỉ rõ mốc nào còn cho phép hủy, ai xác nhận mốc đó và kết quả cuối của các thao tác chạy gần nhau.

Nếu yêu cầu hủy đến khi thanh toán đang chờ kết quả, hệ thống không được kết luận “chưa thu nên không cần xử lý tiền”. Có thể kết quả thu thành công đến sau. Cần liên kết kết quả đó với yêu cầu hủy đã chấp nhận và chuyển sang luồng xử lý khoản thu tương ứng, không tạo lại một đơn đang được giao.

### 7.3. Nhà bán ngừng hoạt động sau khi đơn đã chốt

Không đổi bên bán lịch sử thành một nhà bán mới chỉ vì sản phẩm được chuyển quản lý. Hệ thống vẫn phải giữ được cam kết và chính sách của giao dịch cũ.

Đồng thời, cần quy tắc vận hành rõ ai tiếp nhận yêu cầu còn mở, ai có quyền duyệt thay thế và lấy nguồn xử lý khoản hoàn ở đâu theo thỏa thuận thực tế. Cấu hình “không tìm thấy nhà bán” không được khiến yêu cầu của khách tự biến mất.

## 8. Tiêu chí nghiệm thu theo hành vi quan sát được

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả cần kiểm chứng |
| :--- | :--- | :--- | :--- |
| AC-01 | Giỏ có hàng của Sen Áo và Gốm Nhà | Khách mở bước xác nhận mua | Mỗi dòng hiển thị đúng bên bán; giá, giảm và phí giao phân bổ khớp tổng phải trả |
| AC-02 | O-104 đã chốt hai bên bán | Nhà bán của sản phẩm trong danh mục bị thay đổi | L1, L2 vẫn giữ định danh bên bán và điều kiện đã chốt |
| AC-03 | Đơn có thanh toán 950.000 đã xác nhận | Khách yêu cầu trả 1 áo ở L1 | Chỉ mở phạm vi trả L1; tính 270.000 theo giả định, không thay trạng thái L2 |
| AC-04 | R-104 đã tồn tại và đang xử lý | Cùng ý định được gửi lại | Trả lại yêu cầu đang có; không phát sinh hoàn lặp |
| AC-05 | Khoản hoàn đã duyệt nhưng chưa có kết quả cuối | Khách kiểm tra tiến độ | Hiển thị đang hoàn và đúng đầu mối theo dõi, chưa hiển thị đã hoàn |
| AC-06 | Nguồn tồn có đúng 1 đơn vị | Hai yêu cầu đặt cạnh tranh giữ chỗ | Chỉ một yêu cầu được cấp 1 đơn vị; yêu cầu còn lại có kết quả xác định |
| AC-07 | Hủy một dòng đã được chấp nhận trong lúc thanh toán chưa rõ kết quả | Kết quả thu thành công hợp lệ đến sau | Khoản thu được liên kết và xử lý theo hủy; không bỏ sót tiền, không tự phục hồi giao hàng |
| AC-08 | L1 đã hoàn 270.000 cho 1 áo | Khách tạo yêu cầu trả tiếp | Kiểm tra đúng lượng còn lại và lịch sử hoàn; không cho trả hoặc hoàn vượt phần còn hợp lệ |

Các tiêu chí cần được bổ sung với trạng thái, bằng chứng và giới hạn thời gian mà dự án thực sự chấp thuận. Không tự viết thời hạn cam kết cho khách nếu doanh nghiệp chưa quyết định.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
| :--- | :--- | :--- |
| Thấy logo sàn nên ghi sàn là bên bán của mọi dòng | Hiển thị sai chủ thể giao dịch, phân công sai khiếu nại | Xác định theo mô hình đã xác nhận và chốt bên bán ở cấp dòng |
| Đơn vị thu hộ cũng được gán quyền duyệt mọi khoản hoàn | Bên thực hiện thanh toán phải quyết định nội dung họ không có thẩm quyền | Tách quyền duyệt khỏi quyền khởi tạo và kết quả thực hiện hoàn |
| Trả hàng theo mã đơn tổng mà không chọn dòng và lượng | Hủy hoặc hoàn cả phần của nhà bán khác | Xác định dòng, số lượng, thành phần tiền và chủ thể xử lý |
| Hoàn theo giá niêm yết mà bỏ giảm giá đã phân bổ | Hoàn vượt khoản khách đã trả cho hàng | Dùng bản chốt giá và lịch sử hoàn của dòng |
| Chuyển yêu cầu sang nhà bán rồi đóng vụ việc | Khách không còn đầu mối khi nhà bán không phản hồi | Chỉ đóng khi đạt điều kiện kết thúc; giữ người theo dõi và quy tắc chuyển cấp |
| Đã duyệt hoàn là hiển thị đã hoàn | Khách tưởng đã nhận lại tiền dù thao tác còn chờ hoặc lỗi | Tách trạng thái duyệt, đang thực hiện và kết quả cuối |
| Gán người bán theo cấu hình sản phẩm hiện tại | Làm sai lịch sử giao dịch khi danh mục thay đổi | Lưu dấu thông tin của thời điểm chốt đơn và truy vết thay đổi |

## Bài thực hành

### Bài 1. Bản đồ vai trò cho mô hình giao hàng thẳng

Cửa hàng Vườn Xanh đứng tên bán cây, xác nhận giá và nhận yêu cầu đổi trả. Vườn ươm Bình Minh đóng gói giao hàng theo yêu cầu của Vườn Xanh. Vườn Xanh tổ chức thu khoản trả trước qua dịch vụ thanh toán P.

Hãy lập bảng bên bán, bên tổ chức thu tiền, bên xử lý thanh toán, bên thực hiện giao hàng và đầu mối khách hàng. Chỉ ra hai thông tin phải xác nhận thêm trước khi chốt luồng hoàn tiền.

### Bài 2. Tính hoàn trong đơn hai nhà bán

Đơn O-104 đã thu 950.000 đồng: L1 của Sen Áo có 2 áo, tiền hàng sau giảm 540.000 và phí giao 30.000; L2 của Gốm Nhà có 1 bộ trà, tiền hàng sau giảm 360.000 và phí giao 20.000. Sàn là đầu mối khách hàng, nhà bán thẩm định phần hàng của mình. Khách chỉ yêu cầu trả bộ trà L2. Giả định riêng cho bài này: trả đủ bộ được hoàn 360.000 tiền hàng và toàn bộ 20.000 phí giao của L2; L1 không thay đổi. Đây là nhánh độc lập, chưa có lần hoàn áo nào.

Xác định bên bán xử lý điều kiện trả, số tiền hoàn, khoản thu còn lại của đơn và các dữ liệu cần đối chiếu trước khi thực hiện.

### Bài 3. Yêu cầu bị chuyển vòng

Khách báo áo lỗi. Sàn yêu cầu liên hệ nhà bán, nhà bán yêu cầu liên hệ vận chuyển, vận chuyển nói chỉ nhận nhiệm vụ giao hàng. Mô hình đã chấp thuận là sàn làm đầu mối; nhà bán thẩm định lỗi; vận chuyển thu hồi hàng sau khi có lệnh.

Hãy mô tả quy trình đúng gồm người tiếp nhận, bên quyết định, bên thực hiện và điều kiện đóng yêu cầu. Không tự đặt thời hạn hoặc chính sách bồi thường.

### Bài 4. Thanh toán thành công đến sau hủy

Một dòng đơn có khoản phải trả 420.000. Hệ thống đã chấp nhận hủy khi thanh toán còn chờ; sau đó nhận được kết quả thu thành công 420.000, rồi cùng kết quả này được gửi lại lần nữa. Giả định khoản thu phải được hoàn đầy đủ theo chính sách hủy của tình huống.

Viết ba tiêu chí nghiệm thu để không giao hàng lại, không bỏ sót khoản hoàn và không hoàn trùng. Nêu bằng chứng để được chuyển từ đang hoàn sang đã hoàn.

### Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý cho bốn bài thực hành</summary>

1. Vườn Xanh là bên bán và đầu mối khách hàng theo đề; Bình Minh chỉ thực hiện đóng gói, giao hàng; P xử lý thanh toán. Vườn Xanh tổ chức thu theo dữ kiện cửa hàng nhận trả trước qua P, nhưng cần xác nhận tài khoản tiếp nhận cụ thể. Trước khi chốt hoàn còn phải xác nhận ai có quyền duyệt, ai khởi tạo hoàn và cơ chế xử lý tiền theo giao dịch gốc. Không chuyển tư cách bên bán sang vườn ươm chỉ vì họ gửi hàng.
2. Gốm Nhà là bên bán thẩm định phần bộ trà theo mô hình. Hoàn `360.000 + 20.000 = 380.000`; khoản thu sau hoàn của nhánh này là `950.000 − 380.000 = 570.000`. Đối chiếu L2, số lượng đã giao/chưa trả, giao dịch thu, lịch sử hoàn, chính sách phí giao và quyền duyệt. Không cộng thêm hoàn áo của một nhánh khác.
3. Sàn tiếp nhận và giữ mã theo dõi; nhà bán quyết định điều kiện lỗi/đổi trả; vận chuyển thu hồi khi được giao nhiệm vụ. Sàn tiếp tục cập nhật và chuyển cấp nếu thiếu kết quả. Chỉ đóng khi có kết quả nghiệp vụ và các tác vụ liên quan đã đạt điều kiện kết thúc được thỏa thuận; việc chuyển yêu cầu không phải điều kiện đóng.
4. Tiêu chí thứ nhất: kết quả thu đến sau không làm dòng đã hủy quay lại giao hàng. Tiêu chí thứ hai: ghi nhận đúng khoản thu 420.000, liên kết hủy và tạo một nghĩa vụ hoàn đủ 420.000. Tiêu chí thứ ba: kết quả thu lặp và thao tác gửi lại không sinh lần hoàn thứ hai cho cùng nghĩa vụ. Chỉ chuyển sang đã hoàn khi có kết quả hoàn hợp lệ gắn đúng mã hoàn, số tiền và giao dịch liên quan, không chỉ dựa vào thông báo đã tiếp nhận lệnh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tài khoản nhận tiền không đủ để xác định ai là bên bán?
2. Một đơn hàng có hai nhà bán nhất thiết phải có hai lần thanh toán không?
3. Ai cần theo dõi khi nhà bán đã duyệt trả hàng nhưng thao tác hoàn tiền đang lỗi?
4. Vì sao phải giữ bên bán và chính sách theo thời điểm chốt đơn?
5. Vì sao quyền tiếp nhận khiếu nại không đồng nghĩa với quyền quyết định mọi khoản hoàn?

<details>
<summary>Mở gợi ý trả lời</summary>

1. Khoản tiền có thể được tiếp nhận theo cơ chế thu hộ; vai trò trong dòng tiền khác vai trò cam kết bán. Phải đối chiếu chủ thể và điều kiện của giao dịch.
2. Không. Hai nhà bán có thể cùng được phân bổ từ một thanh toán tập trung nếu mô hình cho phép. Vẫn phải giữ phạm vi tiền và trách nhiệm của từng dòng.
3. Đầu mối khách hàng tiếp tục theo dõi đến kết quả; bên có quyền khởi tạo và đơn vị xử lý thanh toán xử lý lỗi theo trách nhiệm đã phân công. Không đóng vụ việc chỉ vì đã duyệt.
4. Nếu chỉ lấy cấu hình hiện tại, thay đổi danh mục hoặc chính sách có thể làm sai quyền lợi của giao dịch cũ. Dấu thông tin đã chốt giúp kiểm chứng đúng cam kết.
5. Tiếp nhận là quản lý yêu cầu, còn duyệt hoàn là quyền ra quyết định nghiệp vụ. Tách hai quyền giúp yêu cầu được xử lý đúng thẩm quyền mà vẫn có một đầu mối cho khách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng đơn hiển thị và lưu được đúng chủ thể bán đã xác nhận, kể cả giỏ có nhiều nhà bán.
- [ ] Vai trò tổ chức thu, tiếp nhận khoản thu, xử lý thanh toán và khởi tạo hoàn được phân biệt bằng chủ thể cụ thể.
- [ ] Từng loại yêu cầu có đầu mối tiếp nhận, bên quyết định, bên thực hiện và người theo dõi đến kết quả cuối.
- [ ] Tổng tiền hàng sau giảm và phí giao phân bổ khớp khoản phải trả; trả một phần không hoàn nhầm phần của nhà bán khác.
- [ ] Giá, ưu đãi, bên bán và phiên bản chính sách theo thời điểm chốt đơn truy nguyên được sau khi danh mục thay đổi.
- [ ] Cạnh tranh mua đơn vị cuối chỉ tạo một giữ chỗ hợp lệ; yêu cầu còn lại có kết quả và đầu mối xử lý rõ ràng.
- [ ] Cùng yêu cầu trả hàng hoặc kết quả thanh toán gửi lại không tạo nghĩa vụ hoàn hoặc lệnh hoàn trùng.
- [ ] Hủy đã chấp nhận được đối chiếu với kết quả thu đến sau, không tự khôi phục giao hàng hoặc bỏ sót khoản thu.
- [ ] Hoàn một phần kiểm soát cả lượng còn được trả và tiền còn được hoàn, bao gồm nghĩa vụ hoàn đang xử lý.
- [ ] Trạng thái đã hoàn và điều kiện đóng vụ việc dựa trên bằng chứng hợp lệ; nhánh chờ hoặc lỗi vẫn có người theo dõi.

## 9. Ghi nhớ khi bàn giao yêu cầu

Một bản phân tích tốt không dừng ở tên tổ chức. Nó chỉ ra **ai làm gì, cho dòng hàng nào, ở mốc nào, với bao nhiêu tiền và dựa trên bằng chứng nào**.

Trước khi bàn giao, hãy thử lần theo một yêu cầu hủy hoặc trả một phần từ lúc khách gửi đến khi tiền được xử lý xong. Nếu gặp đoạn “bên khác tự lo” mà không có người theo dõi, quyền quyết định, thông tin đối chiếu và điều kiện kết thúc, bản đồ trách nhiệm vẫn chưa hoàn chỉnh.

## Tài liệu tham khảo

1. [OECD — Recommendation of the Council on Consumer Protection in E-commerce](https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0422). Tra cứu các phần nhận diện doanh nghiệp, thông tin giao dịch và giải quyết tranh chấp để rà soát bản đồ đầu mối với khách; đây là khung tham khảo, không thay cho xác nhận quy định áp dụng cho dự án.
2. [Stripe Connect — Create separate charges and transfers](https://docs.stripe.com/connect/separate-charges-and-transfers). Tham khảo một cơ chế có khoản thu trên tài khoản nền tảng và chuyển tiền đến nhiều tài khoản kết nối; dùng để phân biệt thu tiền với phân bổ, không suy ra tư cách bên bán từ cấu hình thanh toán.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn toàn phần, hoàn một phần, kết quả chờ hoặc thất bại và khác biệt theo loại giao dịch Connect; dùng để đặt câu hỏi về bằng chứng cập nhật trạng thái và bên xử lý hoàn.

Ví dụ Chợ Mây là giả định độc lập với Stripe. Khi thiết kế cho một cổng thanh toán cụ thể, cần đối chiếu tài liệu hiện hành và thỏa thuận của đúng cổng, không sao chép cơ chế của nguồn tham khảo thành chính sách chung.
