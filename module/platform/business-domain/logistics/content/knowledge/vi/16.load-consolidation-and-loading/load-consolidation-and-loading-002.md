# Gom kiện vào bao, lồng hoặc pallet và lưu danh sách thành phần

> **Trọng tâm bài học:** Thiết kế việc gom kiện thành đơn vị có mã, danh sách thành phần và phiên bản chốt để truy được phạm vi mỗi lần bàn giao. **Nguyên tắc cốt lõi:** Chỉ thay đổi được chấp nhận mới làm đổi thành phần có hiệu lực; quét trùng, sự kiện đến muộn và điều chỉnh sau đóng không được âm thầm sửa lịch sử hoặc tạo bằng chứng giao hàng, thu COD không có thật.

## Mục tiêu học tập

- Phân biệt kiện, vận đơn, đơn hàng, lần giao với tài sản chứa, phiên gom và phiên bản danh sách.
- Xác định điều kiện nhận/rút kiện và điều kiện đóng cho bao, lồng hoặc pallet theo hướng xử lý, sức chứa và quyền quản lý.
- Thiết kế danh sách thành phần, nhật ký thao tác và bằng chứng bàn giao có thể đối chiếu đến từng mã kiện.
- Xử lý quét trùng, tranh chấp hai đích và sự kiện ngoại tuyến đến muộn mà không tạo hai quan hệ chứa cùng hiệu lực.
- Viết tiêu chí nghiệm thu cho chốt phiên bản, mở lại, tiếp nhận thiếu/thừa và báo cáo vận đơn nhiều kiện không cộng trùng COD.

## Bối cảnh và phạm vi thao tác gom

Tại kho hoặc điểm trung chuyển, nhân viên thường không bàn giao từng kiện riêng lẻ. Các kiện cùng hướng xử lý được gom vào bao, lồng hoặc pallet để di chuyển, kiểm đếm và xếp tải theo một đơn vị lớn hơn. Nếu chỉ ghi “đã gom 30 kiện” mà không lưu được 30 mã kiện cụ thể, lần bàn giao tiếp theo không thể biết kiện nào thực sự đi trong đơn vị đó.

Phân tích nghiệp vụ cần trả lời được bốn câu hỏi:

- Kiện nào đang nằm trong bao, lồng hoặc pallet nào?
- Ai xác nhận thành phần, ở đâu và vào lúc nào?
- Danh sách nào là căn cứ khi đóng, bàn giao hoặc mở lại đơn vị gom?
- Nếu quét trùng, thiếu kiện, đưa nhầm kiện hoặc đồng bộ muộn, bằng chứng nào quyết định cách xử lý?

Trong bài này, **đơn vị gom** là đối tượng được quản lý bằng một mã riêng để chứa và xử lý một tập kiện. Thuật ngữ này không hàm ý rằng bao, lồng hay pallet có cùng cách niêm phong, sức chứa hoặc điều kiện vận hành. Bài học tập trung vào hàng hóa thông thường và luồng vận hành hợp lệ; điều kiện chấp nhận hàng đặc thù phải được phân tích riêng.

Gom kiện không đồng nghĩa với xác nhận đã xếp lên xe, đã rời kho hay đã giao người nhận. Đó là các mốc nghiệp vụ khác, cần bằng chứng và người chịu trách nhiệm tương ứng. Danh sách thành phần giúp các mốc sau xác định phạm vi, nhưng không tự chứng minh rằng việc di chuyển đã xảy ra.

## 1. Xác định đúng các đối tượng cần theo dõi

### Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán gom | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu xử lý của khách hàng; có thể gồm nhiều món hàng | Một đơn hàng luôn nằm trọn trong một bao |
| Kiện hàng | Đơn vị vật lý có mã để quét và theo dõi trong kho, trung chuyển, giao nhận | Hai lần quét mã là hai kiện khác nhau |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của dịch vụ; liên kết với một hoặc nhiều kiện theo quy định đã thống nhất | Mã vận đơn và mã kiện luôn là cùng một mã |
| Lần giao | Một lần tổ chức giao đến người nhận, có kết quả và bằng chứng giao tương ứng | Kiện được gom hoặc rời kho là một lần giao thành công |
| Đơn vị gom | Bao, lồng hoặc pallet có mã, trạng thái và danh sách thành phần | Đóng đơn vị gom làm tất cả vận đơn bên trong hoàn tất |

Quan hệ giữa đơn hàng, vận đơn và kiện phải theo mô hình thực tế của dịch vụ. Trong ví dụ của bài, một vận đơn có thể gồm nhiều kiện; mỗi kiện được theo dõi độc lập và chỉ có tối đa một đơn vị gom trực tiếp đang hiệu lực tại một thời điểm. Quy tắc này cho phép một vận đơn có hai kiện nằm ở hai đơn vị gom khác nhau mà không coi đó là hai vận đơn.

### Phân biệt tài sản chứa và phiên gom

Lồng hoặc pallet có thể được tái sử dụng. Vì vậy, mã tài sản `LG-018` không đủ để xác định nội dung của mọi chuyến từng dùng lồng đó. Cần phân biệt:

- **Tài sản chứa:** chiếc lồng hoặc pallet cụ thể, nếu doanh nghiệp theo dõi tài sản.
- **Phiên gom:** một lần sử dụng tài sản để tạo một đơn vị gom có vòng đời và danh sách thành phần riêng.
- **Phiên bản danh sách:** nội dung tại một lần xác nhận hoặc lần đóng cụ thể của phiên gom đó.

Ví dụ, tài sản `LG-018` hôm nay dùng cho đơn vị gom `HU-680`, hôm sau dùng cho `HU-725`. Tra cứu `HU-680` vẫn phải hiển thị được thành phần đã bàn giao hôm trước, không bị thay bằng nội dung mới của `LG-018`.

Đối với bao dùng một lần, doanh nghiệp có thể dùng cùng một mã cho bao và phiên gom nếu quy tắc mã bảo đảm không tái sử dụng. BA cần ghi rõ trường hợp nào được phép, thay vì mặc định mọi vật chứa đều là tài sản luân chuyển.

## 2. Quyết định điều kiện để các kiện được gom chung

Không nên biến việc “quét được mã” thành điều kiện duy nhất để nhận kiện vào đơn vị gom. Nhân viên cần biết vì sao một kiện được nhận hoặc bị chặn, đồng thời có cách xử lý kiện không hợp lệ.

| Nhóm điều kiện | Câu hỏi BA cần làm rõ | Ví dụ quy tắc tại một kho |
|---|---|---|
| Nhận diện | Mã quét thuộc kiện, vận đơn hay tài sản chứa? | Chỉ mã kiện hợp lệ mới được thêm trực tiếp vào bao |
| Quyền quản lý | Kiện đã được kho này tiếp nhận chưa? | Kiện chưa có xác nhận nhận tại kho chuyển sang khu chờ xác minh |
| Trạng thái kiện | Kiện có được phép đi tiếp không? | Kiện đang giữ để xử lý sai nhãn không được đóng vào đơn vị xuất |
| Hướng xử lý | Có cùng điểm đến trung chuyển hoặc cùng luồng vận hành không? | Đơn vị gom đi HUB-B chỉ nhận kiện được phép qua HUB-B |
| Khả năng chứa | Giới hạn theo khối lượng, kích thước, số kiện và bố trí thực tế là gì? | Cảnh báo hoặc chặn theo giới hạn riêng của từng loại đơn vị gom |
| Tính tương thích | Có được gom chung theo chính sách dịch vụ không? | Luồng đi và luồng hoàn được tách nếu kho áp dụng quy định tách luồng |
| Quan hệ hiện hữu | Kiện đã thuộc đơn vị gom khác chưa? | Không được âm thầm chuyển kiện khỏi một bao đã đóng |
| Đích đang thao tác | Nhân viên có đang quét vào đúng đơn vị gom còn mở không? | Màn hình luôn hiển thị mã, loại và hướng đi của đơn vị đang được chọn |

Các ngưỡng sức chứa, cách phân tuyến và chính sách tách luồng là dữ liệu cấu hình của đơn vị vận hành, không phải một con số chung cho toàn ngành. Quy tắc phải chỉ rõ mức nào là cảnh báo, mức nào là chặn, ai được quyết định xử lý ngoại lệ và có cần kiểm tra lại vật lý hay không.

Nếu công đoạn yêu cầu giữ đủ bộ kiện của một vận đơn, cần xác định tổng số kiện kỳ vọng, thời hạn chờ và quyền tách bộ. Nếu công đoạn cho phép đi từng phần, việc một kiện chưa sẵn sàng không được tự động ngăn kiện khác đi tiếp. Dù chọn cách nào, trạng thái tổng hợp của vận đơn phải phản ánh được số kiện đã gom và số còn lại; không dùng một cờ “đã gom” để che việc thiếu bộ.

### Không nhầm sức chứa với tổng khối lượng trên hồ sơ

Tổng khối lượng các kiện có thể dựa trên dữ liệu cân tại kho hoặc dữ liệu khai báo. Khối lượng cả đơn vị sau đóng còn gồm vật chứa và vật tư đóng gói. Chênh lệch giữa hai số là tín hiệu cần xem xét, không tự động chứng minh thừa hoặc thiếu kiện.

Nếu dùng cân để kiểm tra lúc đóng, cần ghi rõ:

- Loại khối lượng: khối lượng kiện, bì hay cả đơn vị gom.
- Nguồn số liệu, đơn vị đo và thời điểm cân.
- Cách xử lý khi kiện chưa có số cân hợp lệ hoặc số đo vượt ngưỡng chênh lệch được kho phê duyệt.

Không thay thế danh sách mã kiện bằng phép chia tổng cân nặng cho khối lượng trung bình.

## 3. Luồng từ mở đơn vị gom đến đóng và bàn giao

### Bước 1: Mở phiên gom

Nhân viên chọn loại bao, lồng hoặc pallet, hướng xử lý và vị trí thao tác. Hệ thống cấp hoặc xác thực mã đơn vị gom chưa bị sử dụng trái quy tắc. Nếu gắn với tài sản chứa, tài sản phải đủ điều kiện sử dụng và chưa bị gắn vào một phiên gom đang hiệu lực khác.

Đơn vị mới ở trạng thái **Đang mở**, danh sách ban đầu rỗng. Cần ghi người mở, kho, vị trí, thời điểm và thiết bị thao tác. Không bắt đầu bằng một danh sách của phiên cũ chỉ vì dùng lại lồng cũ.

### Bước 2: Chọn đích và quét từng kiện

Nhân viên quét mã đơn vị gom để xác lập đích, sau đó quét mã từng kiện. Mỗi lần quét cần phản hồi rõ một trong các kết quả:

- Đã thêm kiện thành công vào đơn vị gom đang hiển thị.
- Kiện đã nằm trong chính đơn vị này, không thêm lần nữa.
- Kiện không đủ điều kiện hoặc đang thuộc đơn vị khác, không cập nhật thành phần.
- Chưa có xác nhận từ hệ thống, thao tác đang chờ đồng bộ hoặc cần xử lý.

Phản hồi phải phân biệt “đã ghi nhận thao tác trên thiết bị” với “đã chấp nhận vào danh sách có hiệu lực”. Khi đổi vị trí làm việc hoặc chuyển sang đơn vị gom mới, nhân viên phải nhận ra đích hiện hành trước khi tiếp tục quét.

Mỗi lần thêm được chấp nhận phải cập nhật đồng nhất quan hệ của kiện, danh sách thành phần và bộ đếm. Không được hiển thị số lượng đã tăng trong khi tra cứu kiện vẫn không biết nó thuộc đơn vị gom nào.

### Bước 3: Xử lý đưa nhầm hoặc rút kiện khi còn mở

Nếu nhân viên phát hiện quét nhầm, thao tác rút kiện cần xác định mã kiện, đơn vị gom, lý do và người thực hiện. Chỉ sau khi hệ thống chấp nhận rút và nhân viên thực hiện xử lý vật lý tương ứng mới đưa kiện sang đích khác.

Không ghi đè đơn vị gom trên hồ sơ kiện mà bỏ qua sự kiện rút khỏi đích cũ. Không chỉ xóa dòng danh sách và làm mất lịch sử đã từng thêm kiện. Trường hợp kiện quét vào nhưng thực tế chưa được bỏ vào bao vẫn cần ghi lý do điều chỉnh đúng bản chất, không tạo một lần bàn giao không có thật.

### Bước 4: Kiểm đếm và đề nghị đóng

Trước khi đóng, người phụ trách đối chiếu số lượng hệ thống với số lượng thực tế hoặc phương pháp kiểm soát đã được kho phê duyệt. Nếu có số lượng kế hoạch, phải phân biệt số kế hoạch với số thực sự được chấp nhận vào danh sách.

Các điều kiện đóng có thể gồm:

1. Không còn thao tác thêm/rút đang chờ xác nhận đối với đơn vị này.
2. Mọi kiện thành phần đều hợp lệ và không có quan hệ đang hiệu lực với đích khác.
3. Số kiểm đếm được xác nhận khớp với danh sách, hoặc có quyết định xử lý chênh lệch theo thẩm quyền.
4. Các kiểm tra bắt buộc về sức chứa, nhãn, hướng đi và bằng chứng đóng đã hoàn tất.
5. Mã niêm phong hoặc biện pháp cố định được ghi nhận nếu quy trình của loại vật chứa yêu cầu.

Đóng tạo một **ảnh chụp danh sách thành phần** được đánh số phiên bản. Mã đơn vị gom, phiên bản và số kiện trên nhãn hoặc bảng kê phải tham chiếu cùng một nội dung. Nếu có thao tác hợp lệ phát sinh đồng thời làm danh sách thay đổi, hệ thống cần yêu cầu kiểm đếm/xác nhận lại theo phiên bản mới, không đóng âm thầm một danh sách khác với danh sách người dùng vừa xem.

### Bước 5: Bàn giao theo đơn vị gom

Khi bàn giao nội bộ, ra khu xuất hoặc sang chuyến xe, người giao và người nhận cần biết đang xác nhận `HU-680`, phiên bản nào, tại vị trí nào và tình trạng bên ngoài ra sao. Quét mã đơn vị gom có thể được dùng để xác nhận cả tập thành phần nếu quy trình cho phép, nhưng phải lưu tham chiếu tới danh sách đã đóng.

Bằng chứng bàn giao đơn vị gom không tương đương với việc người nhận đã kiểm tra trực tiếp từng kiện bên trong. BA phải mô tả mức xác nhận:

- Nhận đơn vị gom theo mã, tình trạng bên ngoài và niêm phong.
- Hoặc đã mở và đối chiếu chi tiết từng kiện.

Không tự sinh nhật ký “đã quét trực tiếp” cho các kiện con khi chỉ quét đơn vị gom. Nếu cần cập nhật mốc xử lý cho kiện theo cha, đó là kết quả suy ra từ sự kiện bàn giao cha, có tham chiếu sự kiện nguồn và phiên bản thành phần tương ứng.

## 4. Mô hình trạng thái và quyền thay đổi thành phần

Một mô hình tham khảo cho đơn vị gom:

```mermaid
flowchart TD
    A["Đang mở"] -->|Đủ điều kiện đóng và chốt danh sách| B["Đã đóng"]
    B -->|Bàn giao được chấp nhận| C["Đã bàn giao"]
    B -->|Mở lại được phê duyệt và giữ bản cũ| A
    C -->|Bên nhận mở và đối chiếu| D["Đang tháo dỡ"]
    D -->|Mọi thành phần có kết quả hoặc hồ sơ ngoại lệ được giao xử lý| E["Kết thúc"]
    A -->|Hủy phiên rỗng hợp lệ| F["Đã hủy"]
```

Đây là mô hình phân tích, không phải tên trạng thái bắt buộc của mọi hệ thống. Điểm quan trọng là mỗi chuyển trạng thái có điều kiện và bằng chứng cụ thể.

| Trạng thái | Thao tác thành phần | Điều kiện hoặc giới hạn |
|---|---|---|
| Đang mở | Thêm, rút kiện theo quyền | Mỗi thao tác phải được kiểm tra và lưu lịch sử |
| Đã đóng | Không sửa trực tiếp danh sách đã chốt | Muốn thay đổi cần mở lại hợp lệ, ghi lý do và giữ bản đã đóng trước đó |
| Đã bàn giao | Không cho bên giao tự ý sửa thành phần | Phát sinh sai lệch phải gắn với bàn giao, được bên đang giữ hàng xác minh |
| Đang tháo dỡ | Xác nhận lấy kiện ra và đối chiếu | Kiện kỳ vọng chưa thấy phải nằm trong danh sách chênh lệch, không bị xóa như thể chưa từng có |
| Kết thúc/Đã hủy | Không thêm kiện | Tái sử dụng vật chứa bằng phiên gom mới, không hồi sinh lịch sử cũ |

**Mở lại không phải là xóa lần đóng.** Khi mở lại, phải giữ được người phê duyệt, lý do, phiên bản bị thay thế và việc xử lý niêm phong cũ nếu có. Sau điều chỉnh, lần đóng tiếp theo tạo phiên bản mới. Nếu bản cũ đã được in hoặc gửi cho bộ phận sau, cần có cách nhận biết bản đó hết hiệu lực.

Ở điểm nhận, kiện bị thiếu vật lý không thể được “rút bình thường” chỉ để bộ đếm về không. Phải lập chênh lệch thiếu theo danh sách đã bàn giao, gắn người xử lý và kết quả xác minh. Đơn vị gom chỉ kết thúc theo điều kiện rõ ràng: tất cả thành phần đã được tháo dỡ có xác nhận hoặc đã chuyển sang hồ sơ ngoại lệ được phân công, không còn tình trạng chưa được giải thích.

### Một cấp hay nhiều cấp chứa?

Luồng cơ sở của bài dùng quan hệ trực tiếp **đơn vị gom → kiện**. Nếu vận hành đặt bao vào lồng hoặc lồng lên pallet và muốn theo dõi nhiều cấp, cần bổ sung quy tắc riêng trước khi triển khai:

- Một đối tượng chỉ có tối đa một cha trực tiếp đang hiệu lực; không tạo chu trình chứa lẫn nhau.
- Khi một bao đã nằm trong lồng đã đóng, không được rút kiện trong bao mà bỏ qua quyền kiểm soát của các cấp bên ngoài.
- Lưu riêng danh sách con trực tiếp và tập mã kiện cuối cùng tại thời điểm đóng/bàn giao.
- Báo cáo phân biệt “hai bao trong lồng” với “hai mươi kiện trong lồng”. Không cộng số bao với số kiện để tính số kiện hàng.
- Mọi thay đổi ảnh hưởng thành phần bên trong cần làm mất hiệu lực hoặc yêu cầu chốt lại các danh sách cấp trên liên quan, theo chính sách đã thống nhất.

Không nên giả vờ hỗ trợ nhiều cấp bằng cách thêm cả mã bao và mã kiện vào một danh sách không có loại đối tượng. Cách đó dễ làm cùng một kiện được tính hai lần.

## 5. Danh sách thành phần và dấu vết cần lưu

Danh sách thành phần không chỉ phục vụ màn hình đang quét. Nó còn là căn cứ đối soát giữa ca làm, giữa kho và giữa lần giao nhận trách nhiệm. Cần phân biệt **thành phần hiện tại**, **ảnh chụp khi đóng** và **nhật ký thay đổi**.

### Thông tin cấp đơn vị gom

| Nhóm thông tin | Nội dung tối thiểu cần cân nhắc | Mục đích |
|---|---|---|
| Định danh | Mã đơn vị gom, loại, mã tài sản chứa nếu có | Không nhầm phiên sử dụng |
| Hướng xử lý | Kho mở, đích trung chuyển hoặc luồng được phép | Kiểm tra gom đúng hướng |
| Trạng thái | Trạng thái hiện hành, vị trí/người giữ đã xác nhận | Biết thao tác nào còn hợp lệ |
| Chốt danh sách | Phiên bản, thời điểm đóng, người đóng, số kiện duy nhất | Xác định đúng phạm vi bàn giao |
| Bằng chứng vật lý | Mã niêm phong nếu áp dụng, kết quả kiểm đếm, số cân và nguồn | Đối chiếu khi có chênh lệch |
| Bàn giao | Mã sự kiện bàn giao, bên giao/nhận, thời điểm, tình trạng ghi nhận | Xác định trách nhiệm qua mốc chuyển giao |

### Thông tin từng dòng thành phần

Mỗi dòng cần có mã kiện và mã đơn vị gom, kèm trạng thái quan hệ hiện hành. Liên kết với vận đơn giúp điều tra nhưng không thay thế mã kiện. Các trường truy vết quan trọng gồm:

- Sự kiện thêm được chấp nhận, người thao tác, thiết bị và vị trí.
- Thời điểm thiết bị ghi nhận và thời điểm hệ thống tiếp nhận.
- Sự kiện rút hoặc chuyển, lý do, người thực hiện/phê duyệt nếu có.
- Phiên bản danh sách đóng mà kiện xuất hiện trong đó.
- Kết quả tháo dỡ hoặc hồ sơ chênh lệch tại nơi nhận.

Các thuộc tính có thể thay đổi như tuyến xử lý cần được xác định là lấy theo dữ liệu hiện tại hay lưu lại theo thời điểm đóng. Nếu báo cáo bàn giao dùng tuyến hiện tại, một lần sửa tuyến sau đó có thể làm người dùng hiểu nhầm rằng lúc đóng kho đã gom sai. Thông tin nào là căn cứ lịch sử thì phải giữ được giá trị hoặc tham chiếu phiên bản tại mốc đó.

Không cần đưa tên, số điện thoại hay địa chỉ đầy đủ của người nhận lên bảng kê gom nội bộ nếu mã kiện, mã vận đơn và hướng xử lý đã đủ dùng. Người vận hành cần thấy thông tin phù hợp công việc, không mặc định mọi người quét mã đều được xem toàn bộ thông tin giao hàng hoặc tiền thu hộ.

### Nhật ký thao tác khác danh sách được chấp nhận

Một nhật ký quét có thể gồm kết quả thành công, trùng, bị từ chối và chờ xác nhận. Chỉ các thay đổi quan hệ đã được chấp nhận mới quyết định thành phần hiện hành.

Ví dụ về dữ liệu sự kiện phục vụ nghiệp vụ:

```text
Mã sự kiện: EV-3021
Loại: THÊM_KIỆN
Kiện: K-803
Đích: HU-680
Người thao tác: NV-07
Thiết bị: SC-03
Thời điểm ghi nhận tại thiết bị: 08:12:04
Thời điểm hệ thống tiếp nhận: 08:12:05
Kết quả: CHẤP_NHẬN
Phiên bản danh sách sau thao tác: 3
```

Mã sự kiện giúp nhận biết một yêu cầu được gửi lại. Kiểm tra quan hệ đang hiệu lực giúp chặn cả trường hợp nhân viên quét cùng kiện bằng một yêu cầu mới. Cần cả hai lớp kiểm soát này: loại trùng thông điệp không tự giải quyết được mọi lần quét vật lý lặp lại.

## 6. Xử lý quét trùng, xung đột và cập nhật sai thứ tự

### Quét trùng cùng đơn vị gom

Nếu `K-803` đã thuộc `HU-680`, quét lại không tạo dòng thành phần thứ hai, không tăng số kiện và không tăng tổng cân thêm lần nữa. Giao diện nên thông báo “Kiện đã có trong HU-680” thay vì báo thêm thành công lần nữa. Nhật ký vẫn có thể giữ lần quét lặp để hỗ trợ kiểm tra thao tác.

Nếu một yêu cầu bị gửi lại do mất phản hồi, kết quả trả về phải tương ứng với yêu cầu ban đầu. Không được tạo thêm tác động chỉ vì hệ thống nhận cùng thông điệp lần thứ hai.

### Hai thiết bị nhận cùng một kiện vào hai đích

Hai thiết bị cùng quét `K-804` vào `HU-680` và `HU-681`. Quy tắc một cha trực tiếp đang hiệu lực phải được giữ tại thời điểm hệ thống chấp nhận, không chỉ kiểm tra trên màn hình trước khi gửi.

Một yêu cầu có thể được chấp nhận, yêu cầu còn lại phải trả về xung đột hoặc yêu cầu xác minh. Hệ thống không được tự chọn đích theo thiết bị có đồng hồ muộn hơn. Khi thông tin hệ thống và vị trí kiện ngoài kho khác nhau, phải kiểm tra thực tế trước khi hoàn tất điều chuyển.

### Kiện đến sau khi đơn vị gom đã đóng

Một sự kiện thêm có thời điểm trên thiết bị sớm hơn giờ đóng nhưng đến hệ thống sau khi đã đóng không mặc nhiên được chèn vào ảnh chụp đã chốt. Có thể đồng hồ thiết bị sai, thao tác chưa được chấp nhận, hoặc việc đóng đã bỏ sót yêu cầu đang chờ.

Cách xử lý cần thể hiện trong yêu cầu:

1. Giữ nguyên ảnh chụp đã đóng và bằng chứng đã bàn giao nếu có.
2. Đưa sự kiện muộn vào hàng chờ đối chiếu, nêu rõ đích đã đóng và quan hệ hiện tại của kiện.
3. Kiểm tra kiện thực tế đang ở đâu, đơn vị gom còn do ai giữ, có còn được mở lại hay không.
4. Chấp nhận điều chỉnh chỉ qua quy trình phù hợp, tạo dấu vết và phiên bản mới nếu được phép; không sửa lùi lịch sử âm thầm.

Thời điểm thiết bị ghi nhận là bằng chứng hỗ trợ. Nó không đủ để ghi đè một chuỗi trách nhiệm đã xác nhận.

### Mất kết nối tại khu gom

Nếu cho phép quét khi mất mạng, phải mô tả rõ mức bảo đảm mà kho có thể thực hiện. Một phương án là hiển thị thành phần chờ đồng bộ riêng, chưa cho đóng/bàn giao chính thức đến khi các thao tác được hệ thống chấp nhận. Phương án khác cần cơ chế kiểm soát ngoại tuyến đã được thiết kế và phê duyệt riêng; không thể chỉ đổi nhãn nút thành “đã lưu”.

Khi kết nối lại, kiểm tra từng thao tác theo trạng thái hiện tại và quan hệ có hiệu lực. Ví dụ, thiết bị A còn giữ thao tác thêm `K-805` ngoại tuyến trong khi thiết bị B đã đưa kiện đó vào một đơn vị khác. Gửi lại phải tạo xung đột để xử lý, không ghi đè quan hệ của B và không làm cùng kiện xuất hiện hợp lệ ở cả hai đích.

Màn hình đối soát cần cho biết bao nhiêu thao tác đã được chấp nhận, bao nhiêu bị trùng, bao nhiêu xung đột và bao nhiêu còn chờ. Một thông báo “đồng bộ xong” không đủ nếu nhân viên vẫn không biết kiện nào cần kiểm tra.

## 7. Sản phẩm mẫu: một vận đơn đi hai đơn vị gom

Các mã, số lượng và thời điểm sau là dữ liệu minh họa tự chứa, không phải định mức vận hành.

Kho HUB-A đang gom hàng đi HUB-B. Mỗi đơn vị gom trong ví dụ có tối đa 4 kiện và tối đa 20 kg khối lượng kiện. Không xét khối lượng bì trong ngưỡng này. Kho cho phép các kiện của cùng vận đơn đi riêng; mọi thao tác đóng cần đồng bộ xong và kiểm đếm khớp. Ví dụ không dùng quan hệ chứa nhiều cấp.

| Mã kiện | Vận đơn | Khối lượng kiện đã xác nhận | Điều kiện ban đầu |
|---|---|---:|---|
| K-801 | VD-901 | 4 kg | Hợp lệ, đi HUB-B |
| K-802 | VD-901 | 3 kg | Hợp lệ, đi HUB-B |
| K-803 | VD-902 | 5 kg | Hợp lệ, đi HUB-B |
| K-804 | VD-903 | 2 kg | Hợp lệ, đi HUB-B |
| K-805 | VD-904 | 4 kg | Hợp lệ, đi HUB-C |

`HU-680` và `HU-681` đều là đơn vị gom đang mở đi HUB-B. Kế hoạch ban đầu của `HU-680` là nhận `K-801`, `K-802`, `K-803`. Chuỗi thao tác được hệ thống tiếp nhận như sau:

| Thứ tự | Thao tác | Kết quả cần có |
|---:|---|---|
| 1 | Thêm K-801 vào HU-680 | Chấp nhận: 1 kiện, 4 kg |
| 2 | Thêm K-802 vào HU-680 | Chấp nhận: 2 kiện, 7 kg |
| 3 | Quét lại K-802 vào HU-680 | Báo đã có: vẫn 2 kiện, 7 kg |
| 4 | Thêm K-805 vào HU-680 | Chặn do sai hướng: vẫn 2 kiện, 7 kg |
| 5 | Thêm K-803 vào HU-680 | Chấp nhận: 3 kiện, 12 kg |
| 6 | Rút K-802 khỏi HU-680 vì đổi vị trí gom | Chấp nhận có lý do: 2 kiện, 9 kg |
| 7 | Thêm K-802 vào HU-681 | Chấp nhận: HU-681 có 1 kiện, 3 kg |
| 8 | Kiểm đếm HU-680 thấy 2 kiện; xin đóng | Chốt danh sách gồm K-801 và K-803 nếu các kiểm tra khác đạt |
| 9 | Thử thêm K-804 vào HU-680 đã đóng | Chặn, không thay danh sách đã chốt |

Sau bước 8, bảng kê đóng của `HU-680` chứa đúng 2 mã kiện với 9 kg khối lượng kiện, dù kế hoạch ban đầu là 3 kiện. Lý do rút `K-802` phải giải thích được chênh lệch so với kế hoạch. Không được tự thêm kiện trở lại chỉ để đạt số kế hoạch.

Vận đơn `VD-901` có hai kiện: `K-801` trong `HU-680` đã đóng và `K-802` trong `HU-681` còn mở. Báo cáo phù hợp là “1/2 kiện đã nằm trong đơn vị gom đã đóng”; không phải “toàn bộ vận đơn đã đóng gom”, càng không phải “đã giao thành công”.

Nếu điểm nhận mở `HU-680` và chỉ thấy `K-801`, thì `K-803` là chênh lệch thiếu so với ảnh chụp bàn giao. Cần đối chiếu nhật ký thêm, lần đóng, tình trạng khi nhận và bằng chứng bàn giao. Không kết luận người đã quét `K-803` gây mất hàng chỉ từ một dòng nhật ký; lần quét cho biết một mốc, còn trách nhiệm cần dựa trên chuỗi kiểm soát và xác minh thực tế.

### Tiền thu hộ không phải “thành phần vật lý” của bao

Giả sử `VD-901` có số tiền COD dự kiến 600.000 đồng và doanh nghiệp chỉ ghi khoản dự kiến ở cấp vận đơn. Việc hai kiện đi hai đơn vị gom không tạo hai khoản phải thu 600.000 đồng. Nếu bảng kê gom cần hiển thị COD, phải ghi rõ đó là thông tin tham chiếu và quy tắc tổng hợp để tránh cộng trùng vận đơn xuất hiện ở nhiều đơn vị.

Gom hoặc rút kiện không tạo sự kiện đã thu tiền. Khi giao một phần, số tiền thực tế phải dựa trên chính sách thu tiền của dịch vụ, kết quả lần giao, bằng chứng giao hàng và chứng từ thu. Chênh lệch tiền COD được đối soát ở luồng thu hộ, không được “sửa khớp” bằng cách chuyển kiện giữa các bao. Danh sách thành phần chỉ giúp xác định kiện đã đi theo luồng nào khi cần điều tra.

### Sản phẩm đầu ra hoàn chỉnh và kết thúc luồng mẫu

Bảng kê dưới đây là kết quả chốt sau bước 8; bước 9 bị chặn nên không làm đổi bảng kê. Trong sản phẩm mẫu này, **v1 là phiên bản ảnh chụp khi đóng**, độc lập với số lần chỉnh sửa danh sách đang mở. Không suy ra phiên bản đóng từ số thứ tự thao tác.

| Thuộc tính bảng kê | Giá trị chốt |
|---|---|
| Đơn vị gom / luồng | HU-680 / HUB-A đi HUB-B |
| Phiên bản chốt / trạng thái tại mốc chốt | v1 / Đã đóng |
| Số kiện kế hoạch / số kiện thực chốt | 3 / 2 |
| Khối lượng kiện / cách tính | 9 kg / cộng khối lượng K-801 và K-803, không gồm bì |
| Chênh lệch kế hoạch | K-802 đã rút có lý do và được nhận vào HU-681 |
| Điều kiện chốt | Kiểm đếm 2 kiện khớp, không còn thao tác chờ, các kiểm tra bắt buộc đạt |

| Thành phần ảnh chụp HU-680/v1 | Vận đơn tham chiếu | Khối lượng kiện |
|---|---|---:|
| K-801 | VD-901 | 4 kg |
| K-803 | VD-902 | 5 kg |

Nhật ký vẫn giữ lần quét trùng K-802, lần từ chối K-805 và lịch sử rút K-802; ba sự kiện đó không biến thành ba dòng thành phần mới. Quan hệ hiện hành ngay sau đóng là K-801 → HU-680, K-803 → HU-680, K-802 → HU-681; K-804 và K-805 chưa được nhận vào hai đơn vị này trong chuỗi mẫu.

Để đi hết vòng đời, nhánh **bình thường** bổ sung các sự kiện minh họa sau. Các mã bằng chứng chỉ là khóa tham chiếu trong kịch bản, không phải chứng từ thực tế:

| Mốc tiếp theo | Bằng chứng đầu ra và kết quả |
|---|---|
| 10. Xuất bàn giao tại HUB-A | BG-680-X lưu bên giao, bên nhận vận chuyển, địa điểm, thời điểm, tình trạng bên ngoài và tham chiếu HU-680/v1. Đơn vị gom chuyển Đã bàn giao; không ghi giả rằng từng kiện đã được quét trực tiếp. |
| 11. Tiếp nhận tại HUB-B | BG-680-N lưu bên giao vận chuyển và bên nhận HUB-B, thời điểm, tình trạng khi nhận, đối chiếu HU-680/v1. Bản chốt vẫn là v1, không bị thay bằng danh sách theo tuyến hiện tại. |
| 12. Mở và tháo dỡ tại HUB-B | MD-680 ghi người mở; hai kết quả đối chiếu trực tiếp K-801 và K-803 đều khớp. Kết thúc quan hệ chứa hiện hành của từng kiện bằng sự kiện lấy ra; giữ nguyên hai dòng ảnh chụp lịch sử v1. Khi không còn thành phần chưa giải thích, HU-680 chuyển Kết thúc. |

Mỗi bằng chứng bàn giao phải có đủ hai bên và dữ kiện nêu trong bảng, không chỉ lưu một mã BG. Hai mã bàn giao phân biệt chuyển giao ở đầu xuất với tiếp nhận tại đầu đến; quét ở HUB-A không chứng minh kiện đã tới HUB-B. Khi kết thúc nhánh này, vị trí nhận đã xác nhận của hai kiện là HUB-B; chưa có kết quả giao người nhận hay thu COD chỉ từ các mốc trên.

**Nhánh ngoại lệ thay thế bước 12:** nếu chỉ tìm thấy K-801 như tình huống đã nêu, lưu K-803 là thiếu trong hồ sơ CL-680, tham chiếu HU-680/v1 và các bằng chứng bàn giao. Không tạo kết quả “đã lấy K-803 ra” hoặc xóa dòng v1. Giao hồ sơ cho người phụ trách xác minh; chỉ kết thúc đơn vị theo chính sách cho phép chuyển phần chưa tìm thấy sang hồ sơ ngoại lệ đã được phân công. Nhánh thiếu và nhánh đủ hai kiện là hai kết quả thay thế, không cộng dồn.

### Các quyết định thiết kế và tiêu chí kiểm chứng của sản phẩm

1. **Tách phiên gom khỏi tài sản và ảnh chụp khỏi danh sách hiện tại:** dùng HU-680/v1 làm căn cứ cố định. Nhờ đó việc tái dùng lồng hoặc tháo dỡ tại HUB-B không làm mất phạm vi mà bên giao đã cam kết.
2. **Nhận/rút theo mã kiện duy nhất:** ghi sự kiện rút K-802 trước sự kiện nhận vào HU-681, không chỉnh đè mã cha. Cách này vừa giữ giới hạn một cha trực tiếp, vừa giải thích được vì sao số kế hoạch khác số chốt.
3. **Phân biệt mức bằng chứng:** bàn giao cha chỉ chứng minh phạm vi theo ảnh chụp và mức kiểm tra được khai báo; quét con khi tháo dỡ mới là kết quả đối chiếu trực tiếp tại HUB-B. Điều này tránh quy trách nhiệm chỉ dựa vào một tiếng quét thành công.
4. **Tổng hợp theo kiện nhưng đối soát COD theo nghĩa vụ thu:** VD-901 được báo 1/2 kiện nằm trong đơn vị đã đóng tại mốc bước 8; 600.000 đồng chỉ là khoản dự kiến cấp vận đơn. Không gán toàn bộ khoản đó cho cả hai đơn vị hoặc coi mốc gom là đã thu tiền.

| Mã | Given — điều kiện đã có | When — thao tác | Then — kết quả phải kiểm được |
|---|---|---|---|
| AC-01 | K-802 đã được nhận vào HU-680 | Quét lại K-802 | Số lượng và cân nặng vẫn 2 kiện, 7 kg tại bước 3; có kết quả trùng, không thêm quan hệ mới. |
| AC-02 | HU-680 đi HUB-B, K-805 đi HUB-C | Yêu cầu thêm K-805 | Từ chối có lý do sai hướng; danh sách vẫn chỉ gồm K-801 và K-802 tại bước 4. |
| AC-03 | K-802 thuộc HU-680 còn mở | Rút có lý do rồi thêm vào HU-681 | Sau chấp nhận, chỉ HU-681 là cha trực tiếp; hai sự kiện có thể truy lại, HU-680 còn 2 kiện, 9 kg sau bước 6. |
| AC-04 | Danh sách đã kiểm đếm là K-801, K-803, không còn chờ | Người có quyền chốt | Sinh HU-680/v1 đúng 2 mã và 9 kg; nhãn/bảng kê tham chiếu cùng v1. |
| AC-05 | HU-680/v1 đã đóng | Thêm K-804 hoặc nhận yêu cầu đến muộn | v1 không đổi; trả chặn/chờ đối chiếu, không lấy giờ thiết bị làm quyền sửa bản chốt. |
| AC-06 | HUB-B mở HU-680/v1 và chỉ thấy K-801 | Xác nhận chênh lệch | K-803 có hồ sơ thiếu gắn v1 và người xử lý; không có kết quả tháo dỡ giả hoặc khoản COD thực thu tự sinh. |

## 8. Tiêu chí nghiệm thu gắn với vận hành

Tiêu chí cần kiểm tra được cả tác động trên màn hình và dữ liệu/bằng chứng mà các bộ phận sau sử dụng. Các tiêu chí dưới đây dùng giả định của tình huống minh họa.

| Tình huống | Kỳ vọng quan sát được |
|---|---|
| Thêm kiện hợp lệ vào đơn vị đang mở | Chỉ một quan hệ hiệu lực được tạo; bộ đếm, khối lượng và tra cứu kiện thống nhất; có nhật ký chấp nhận |
| Quét trùng cùng kiện, cùng đích | Không tăng số kiện hoặc khối lượng; người quét thấy lý do không thêm |
| Gửi lại đúng yêu cầu sau khi mất phản hồi | Không phát sinh tác động thứ hai; kết quả liên kết được với yêu cầu gốc |
| Hai thiết bị đưa cùng kiện vào hai đích | Không có trạng thái hợp lệ mà kiện đồng thời có hai cha; thiết bị không được nhận kiện nhận thông báo xung đột |
| Quét nhầm mã vận đơn thay vì mã kiện | Xử lý theo quy tắc nhận diện đã thống nhất; không tự thêm mọi kiện của vận đơn chỉ vì một lần quét |
| Kiện sai hướng hoặc đang bị giữ xử lý | Không đổi thành phần; có lý do và luồng xử lý tiếp phù hợp |
| Chạm ngưỡng 4 kiện hoặc 20 kg | Trường hợp đúng ngưỡng và vượt ngưỡng có kết quả theo chính sách; quét trùng không làm vượt ngưỡng giả |
| Rút rồi chuyển kiện khi còn mở | Lịch sử thể hiện rút khỏi đích cũ trước khi chấp nhận vào đích mới; danh sách hai bên khớp |
| Đóng trong khi còn thao tác chờ đồng bộ | Bị chặn theo chính sách ví dụ; không in một bảng kê được coi là đã chốt |
| Đóng trùng thời điểm có người thêm kiện | Không chốt một nội dung khác với nội dung đã được kiểm đếm và xác nhận mà không báo lại |
| Thêm kiện sau đóng hoặc có sự kiện ngoại tuyến đến muộn | Không sửa ảnh chụp cũ; tạo kết quả chặn/chờ đối chiếu với hướng xử lý rõ ràng |
| Mở lại được phép rồi đóng lại | Giữ bản cũ, lý do mở lại và bản mới; người dùng nhận biết phiên bản nào còn hiệu lực |
| Quét cha để bàn giao | Lưu người giao/nhận và phiên bản thành phần; không tạo bằng chứng giả về quét trực tiếp từng kiện |
| Mở tại điểm nhận thấy thiếu/thừa | Có danh sách kỳ vọng và thực nhận; kiện ngoài danh sách không tự được hợp thức hóa, kiện thiếu không bị xóa lịch sử |
| Tái sử dụng cùng lồng | Phiên gom mới không làm thay đổi lịch sử thành phần của phiên trước |
| Vận đơn có nhiều kiện tách đơn vị gom | Báo cáo theo từng kiện và mức hoàn thành của vận đơn, không nhân đôi vận đơn hoặc tiền COD |

Cần kiểm tra thêm quyền mở lại sau đóng, quyền xử lý sau bàn giao và cách nhân viên nhận biết quyền bị từ chối. Một chức năng chặn đúng dữ liệu nhưng không hướng dẫn được người đang giữ kiện phải làm gì vẫn để lại rủi ro vận hành.

## 9. Bộ câu hỏi chốt yêu cầu với kho và trung chuyển

Trước khi chốt phạm vi triển khai, BA nên xác nhận trực tiếp các điểm sau với người phụ trách quy trình:

1. Mã nào đại diện cho kiện, đơn vị gom và tài sản chứa? Có trường hợp mã bị dùng lại không?
2. Điều kiện gom chung theo điểm đến, dịch vụ và luồng đi/hoàn là gì? Ai chịu trách nhiệm khi cần đổi hướng?
3. Kho cho phép tách các kiện của cùng vận đơn không? Màn hình nào cho biết còn bao nhiêu kiện chưa đủ bộ?
4. Đơn vị gom có một cấp hay nhiều cấp? Số lượng đang hiển thị là số con trực tiếp hay số kiện cuối cùng?
5. Số lượng, khối lượng và phương pháp kiểm đếm nào là căn cứ để đóng? Có thể đóng khi chưa đồng bộ không?
6. Ai được rút kiện, mở lại, hủy phiên rỗng và xử lý chênh lệch? Quyền đó hết hiệu lực tại mốc bàn giao nào?
7. Người nhận một đơn vị gom xác nhận nguyên trạng bên ngoài hay xác nhận đủ từng kiện? Bằng chứng được lưu ở đâu?
8. Khi bản danh sách đã in bị thay thế, bộ phận sau làm thế nào để tránh nhận nhầm phiên bản?
9. Khi thiếu/thừa tại điểm nhận, hồ sơ nào theo dõi việc xác minh và điều kiện nào cho phép kết thúc đơn vị gom?
10. Dữ liệu COD có thực sự cần trên bảng kê gom không? Nếu có, làm sao tránh cộng lặp vận đơn nhiều kiện mà không suy ra đã thu tiền?

Kết quả phân tích tốt không chỉ là một màn hình “quét để thêm”. Đó là một cơ chế giúp người ở kho chứng minh được **đơn vị gom nào đã chứa những kiện nào, theo phiên bản nào, tại mốc chuyển giao trách nhiệm nào**, đồng thời không biến thao tác lặp, dữ liệu đến muộn hay điều chỉnh hợp lệ thành lịch sử hàng hóa sai lệch.


## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Tăng số kiện mỗi lần có tiếng quét | Đếm nhật ký thay vì đếm quan hệ được chấp nhận; quét lặp làm sai số lượng và cân nặng | Dùng mã sự kiện để chống gửi lại và kiểm tra mã kiện đã có trong đích. Sai: K-802 quét hai lần thành 2 dòng → Đúng: 1 dòng có hiệu lực, lần sau báo trùng. |
| Dùng mã lồng LG-018 để ghi đè danh sách của ca trước | Nhầm tài sản với phiên gom; không còn chứng minh được hàng đã bàn giao ở chuyến trước | Tạo phiên HU mới cho lần sử dụng mới; giữ ảnh chụp phiên cũ. LG-018 có thể liên kết HU-680 rồi HU-725, không thay nội dung lịch sử HU-680. |
| Sửa trực tiếp bảng kê đã đóng khi phát hiện kiện nhầm | Bỏ qua quyền giữ hàng và phiên bản; bên giao/nhận cầm hai nội dung khác nhau cùng mã | Trước bàn giao: mở lại có quyền, lý do, giữ v1 và đóng v2. Sau bàn giao: chuyển hồ sơ đối chiếu cho bên đang giữ, không cho bên giao tự sửa. |
| Chèn sự kiện ngoại tuyến vào v1 chỉ vì giờ thiết bị sớm hơn giờ đóng | Coi đồng hồ thiết bị là thứ tự nghiệp vụ có thẩm quyền; dễ tạo hai cha hoặc đổi phạm vi trách nhiệm đã xác nhận | Giữ v1, kiểm tra trạng thái và cha hiện tại, đưa thao tác muộn vào đối chiếu. Chỉ điều chỉnh qua luồng cho phép với phiên bản/bằng chứng mới. |
| Quét bao lúc nhận rồi ghi “đã quét trực tiếp” cho mọi kiện con | Đồng nhất xác nhận đơn vị gom với kiểm tra vật lý từng kiện; che mất khả năng thiếu bên trong | Lưu sự kiện nguồn của cha cùng v1 và mức xác nhận bên ngoài. Khi mở bao, ghi riêng kết quả quét con và danh sách thiếu/thừa. |
| Cộng 600.000 đồng cho mỗi bao chứa một kiện của VD-901, rồi đánh dấu đã thu | Nhầm nghĩa vụ COD cấp vận đơn với thành phần và mốc tiền thực thu; nhân đôi khoản phải thu hoặc làm mất chênh lệch | Bảng kê ghi COD tham chiếu, chống cộng lặp theo vận đơn trong phạm vi báo cáo. Tiền thực thu chỉ nhận từ lần giao, bằng chứng giao hàng và chứng từ thu theo chính sách giao một phần. |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với sản phẩm mẫu; mã, giới hạn và thời điểm chỉ có hiệu lực trong từng bài. Chỉ xét hàng thông thường, không chứa nhiều cấp và dùng khối lượng kiện không gồm bì.

### Bài 1. Tính danh sách được chấp nhận

HU-910 đang mở đi HUB-D, giới hạn 4 kiện và 10 kg; không có thao tác chờ. P-11 nặng 2 kg và P-12 nặng 3 kg đều đã nhận tại kho, hợp lệ đi HUB-D; P-13 nặng 1 kg nhưng đi HUB-E. Ba kiện chưa thuộc đơn vị nào. Thứ tự quét là P-11, P-12, P-12, P-13 vào HU-910.

**Đầu ra yêu cầu:** lập bảng kết quả từng lần quét, số kiện và khối lượng sau mỗi lần; liệt kê thành phần cuối cùng và giải thích vì sao số dòng nhật ký không bằng số kiện.

### Bài 2. Đối chiếu sự kiện đến muộn

HU-920 đã đóng v1 lúc 09:01 với P-21 và P-22. Thiết bị A có EV-923 yêu cầu thêm P-23 vào HU-920, ghi ngoại tuyến lúc 09:00 nhưng hệ thống chỉ nhận lúc 09:04. Lúc 09:02, hệ thống đã chấp nhận P-23 vào HU-921 còn mở. Kho quy định không đóng khi còn thao tác chờ đồng bộ; hiện chưa rõ vì sao bước chốt HU-920 không phát hiện EV-923.

**Đầu ra yêu cầu:** nêu kết quả xử lý EV-923, ảnh chụp/quan hệ nào giữ nguyên, dữ kiện cần xác minh và ít nhất 3 quy tắc nghiệm thu để không sửa lùi lịch sử. Phân biệt khắc phục lỗ hổng điều kiện đóng với việc hợp thức hóa thao tác muộn.

### Bài 3. Ranh giới sức chứa và phiên bản kiểm đếm

HU-930 đang mở, giới hạn tối đa 3 kiện và 20 kg, được phép đúng ngưỡng. Danh sách sửa đổi r7 gồm Q-31 = 4 kg, Q-32 = 6 kg, Q-33 = 10 kg, đã kiểm đếm đủ. Các kiện khác đều hợp lệ về hướng và quyền nhận. Hệ thống xử lý tuần tự: (a) thêm Q-34 = 0,5 kg; (b) rút Q-32 có lý do hợp lệ, tạo r8; (c) người A gửi yêu cầu đóng dựa trên r7. Không còn thao tác chờ sau chuỗi này.

**Đầu ra yêu cầu:** xác định kết quả từng thao tác, danh sách và tổng cân cuối chuỗi, điều kiện để đóng lại; viết 3 tiêu chí Given–When–Then cho đúng ngưỡng, vượt ngưỡng và bản kiểm đếm cũ. Phân biệt r7/r8 của danh sách đang mở với phiên bản ảnh chụp khi đóng.

### Bài 4. Thiết kế tiếp nhận thiếu/thừa và ranh giới COD

HU-940/v2 được bàn giao đến HUB-F với R-41, R-42 thuộc VD-940 và R-43 thuộc VD-941. COD dự kiến được quản lý cấp vận đơn: VD-940 là 600.000 đồng, VD-941 là 200.000 đồng, chưa có chứng từ thu. Bên nhận xác nhận bên ngoài nguyên trạng, sau đó mở và quét trực tiếp được R-41, R-43 cùng R-44. R-44 không thuộc v2, chưa rõ vận đơn và nguồn đến. Không có dữ liệu về lần giao người nhận hay chính sách thu khi giao một phần.

**Đầu ra yêu cầu:** lập bảng đối chiếu đủ cả 4 mã, đề xuất thông tin tối thiểu cho hồ sơ chênh lệch và 4 quy tắc nghiệm thu cho nhận thiếu/thừa, kết thúc đơn vị gom và báo cáo COD. Nêu điều gì chưa đủ căn cứ kết luận; không tự chia COD đều cho các kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Lần quét | Kết quả | Số kiện / khối lượng sau xử lý |
|---:|---|---|
| 1 — P-11 | Chấp nhận | 1 / 2 kg |
| 2 — P-12 | Chấp nhận | 2 / 5 kg |
| 3 — P-12 | Trùng cùng đích, không thêm | 2 / 5 kg |
| 4 — P-13 | Từ chối sai hướng | 2 / 5 kg |

Thành phần cuối là P-11 và P-12. Có 4 lần quét nhưng chỉ 2 thay đổi thêm được chấp nhận; đếm các lần quét sẽ tính cả lần lặp và lần bị từ chối.

**Bài 2.** EV-923 phải vào đối chiếu với kết quả xung đột/đích đã đóng, không được thêm ngầm vào v1. Giữ HU-920/v1 = {P-21, P-22} và cha hiện tại của P-23 là HU-921 cho đến khi có quy trình điều chỉnh hợp lệ. Giờ 09:00 trên thiết bị không đủ sức phủ nhận hai quyết định mà hệ thống đã chấp nhận.

Cần kiểm tra vị trí vật lý P-23, ai đang giữ HU-920/HU-921, nhật ký thiết bị A và thông điệp EV-923, nguồn giờ, phiên bản lúc đóng, bằng chứng kiểm đếm, việc báo thao tác chờ và quyền đóng. Chưa đủ căn cứ quy lỗi cá nhân hoặc kết luận P-23 đã thật sự ở HU-920.

Ba quy tắc nghiệm thu tối thiểu:

1. Khi nhận EV-923 sau đóng, v1 và tổng số kiện của HU-920 không đổi; kết quả trả về nêu xung đột, kiện và đích cần kiểm tra.
2. Khi P-23 đã có cha HU-921, không tồn tại thời điểm sau chấp nhận mà P-23 có thêm cha HU-920; gửi lại EV-923 không tạo tác động mới.
3. Khi đề nghị đóng còn thao tác chờ chưa đối soát, phải chặn theo chính sách. Nếu nhật ký cho thấy đã đóng sai điều kiện, tạo hồ sơ điều tra kiểm soát và biện pháp sửa luồng đóng; không “sửa” bằng cách chèn P-23 vào v1.

**Bài 3.** Ban đầu có 3 kiện, 20 kg nên đúng ngưỡng, không bị chặn chỉ do bằng giới hạn. (a) Thêm Q-34 bị từ chối vì thành 4 kiện và 20,5 kg; r7 không đổi. (b) Rút Q-32 được chấp nhận thành r8 = {Q-31, Q-33}, 2 kiện, 14 kg. (c) Đóng dựa trên r7 bị từ chối do bản xác nhận cũ, dù r8 vẫn trong sức chứa. Cần kiểm đếm/xác nhận r8, kiểm tra các điều kiện đóng và gửi lại với r8; khi chấp nhận mới tạo ảnh chụp chốt v1. Số sửa đổi r8 không buộc ảnh chụp mang tên v8.

- Given danh sách 3 kiện, 20 kg, đúng bản xác nhận và đủ mọi điều kiện khác; When đóng; Then được chốt vì kho cho phép bằng giới hạn.
- Given r7 ở giới hạn; When thêm Q-34; Then từ chối có lý do sức chứa, không tăng cân/số kiện hoặc đổi quan hệ Q-34.
- Given r8 đã thay r7; When đóng bằng xác nhận r7; Then yêu cầu kiểm đếm/xác nhận lại, không tạo ảnh chụp cho nội dung người A chưa xác nhận.

**Bài 4.**

| Mã kiện | Kỳ vọng v2 | Thực nhận trực tiếp | Kết quả / xử lý |
|---|---|---|---|
| R-41 | Có | Có | Khớp, ghi xác nhận lấy ra và kết thúc quan hệ chứa hiện hành |
| R-42 | Có | Không | Thiếu, giữ dòng lịch sử v2 và lập hồ sơ tìm/xác minh |
| R-43 | Có | Có | Khớp, ghi xác nhận lấy ra và kết thúc quan hệ chứa hiện hành |
| R-44 | Không | Có | Thừa ngoài danh sách, đưa khu chờ xác minh; không tự nhập ngược vào v2 |

Hồ sơ chênh lệch tối thiểu cần mã hồ sơ, HU-940/v2, từng mã kỳ vọng/thực nhận, loại thiếu/thừa, bên giao/nhận và mốc bàn giao, người mở/đối chiếu, địa điểm/thời điểm, tình trạng bên ngoài, bằng chứng liên quan, người được giao xử lý và trạng thái/kết quả xác minh. Nhận bên ngoài nguyên trạng không chứng minh bên trong đủ; chưa kết luận ai làm mất R-42 hoặc R-44 thuộc chuyến nào.

Bốn quy tắc nghiệm thu:

1. Khi xác nhận thiếu R-42, giữ nguyên v2, lưu hồ sơ thiếu và không tạo sự kiện lấy R-42 ra như đã thấy vật lý.
2. Khi quét R-44, ghi ngoài danh sách và kiểm soát riêng; việc xử lý sau xác minh phải để lại bằng chứng, không tự tăng thành phần v2.
3. Chỉ cho HU-940 kết thúc khi mọi thành phần kỳ vọng đã có kết quả tháo dỡ hoặc hồ sơ ngoại lệ được phân công theo chính sách; R-44 cũng có hồ sơ xử lý, không bị bỏ quên vì không nằm trong v2.
4. Nếu báo cáo COD tham chiếu của **phạm vi HU-940/v2**, tính mỗi vận đơn một lần: 600.000 + 200.000 = 800.000 đồng dự kiến, không phải 1.400.000 đồng và không phải số đã thu. Không suy ra số phải thu khi giao một phần, số thực thu hay lệch thu khi thiếu chính sách, kết quả lần giao, bằng chứng giao hàng và chứng từ thu; cũng không cộng các tổng tham chiếu theo bao nếu một vận đơn có mặt ở nhiều bao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã tài sản chứa không luôn đủ để truy danh sách thành phần đã bàn giao?
2. Chống gửi lại bằng mã sự kiện có loại bỏ được mọi trường hợp quét trùng kiện không? Vì sao?
3. Ảnh chụp khi đóng khác danh sách hiện hành và nhật ký quét ở điểm nào?
4. Khi quét đơn vị gom để bàn giao, có thể khẳng định từng kiện bên trong đã được quét trực tiếp không?
5. Vì sao thời điểm ghi trên thiết bị không tự quyết định việc chấp nhận một thao tác đến sau khi đóng?
6. Một vận đơn hai kiện đi hai bao có tạo hai nghĩa vụ COD hoặc hai lần giao thành công không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tài sản có thể được tái sử dụng qua nhiều phiên gom. Cần mã phiên gom và phiên bản chốt để biết nội dung tại đúng mốc bàn giao, tránh danh sách của lần dùng sau thay lịch sử lần trước.
2. Không. Mã sự kiện nhận ra cùng yêu cầu được gửi lại; hai lần quét mới có thể có hai mã sự kiện khác nhau. Vẫn phải kiểm tra quan hệ kiện–đích đang hiệu lực để không thêm cùng kiện lần nữa hoặc tạo hai cha.
3. Ảnh chụp đóng là tập được chốt tại một mốc và giữ làm căn cứ lịch sử; danh sách hiện hành phục vụ thao tác hiện tại; nhật ký còn chứa cả yêu cầu trùng, bị từ chối hoặc chờ. Vì thế không lấy toàn bộ nhật ký hay nội dung sau tháo dỡ để dựng lại tùy ý bảng kê bàn giao cũ.
4. Không. Đó là bằng chứng về đơn vị gom theo phiên bản và mức xác nhận được khai báo. Chỉ có thể ghi kết quả suy ra có tham chiếu sự kiện cha; kiểm tra trực tiếp từng kiện cần bằng chứng thao tác con riêng.
5. Đồng hồ có thể sai và thao tác ngoại tuyến có thể chưa bao giờ được chấp nhận. Chấp nhận theo giờ đó có thể ghi đè ảnh chụp hoặc quan hệ cha đã có; phải đối chiếu trạng thái, phiên bản và chuỗi bàn giao trước khi điều chỉnh hợp lệ.
6. Không. Quan hệ chứa chỉ cho biết kiện đi theo đơn vị nào. Nghĩa vụ COD theo chính sách vận đơn, còn kết quả lần giao và tiền thực thu cần bằng chứng riêng; nhân đôi theo số bao sẽ làm sai đối soát.

</details>

## Checklist nghiệm thu

- [ ] Phân loại được mã kiện, mã vận đơn, mã tài sản và mã phiên gom; dùng lại tài sản không sửa lịch sử phiên trước.
- [ ] Mỗi lần thêm/rút được chấp nhận làm danh sách, bộ đếm, khối lượng và tra cứu cha của kiện khớp nhau.
- [ ] Quét lại cùng kiện và gửi lại cùng mã sự kiện đều không làm tăng số kiện/khối lượng lần hai.
- [ ] Hai thiết bị cùng nhận một kiện vào hai đích không tạo hai quan hệ cha trực tiếp cùng hiệu lực.
- [ ] Kiện sai hướng, đang bị giữ, chưa nhận tại kho hoặc vượt giới hạn bị xử lý đúng lý do; kiểm thử cả đúng ngưỡng và vượt ngưỡng.
- [ ] Đóng bị chặn khi còn thao tác chờ hoặc phiên bản kiểm đếm đã cũ; nhãn và bảng kê sau chốt cùng tham chiếu đúng ảnh chụp.
- [ ] Mở lại có quyền/lý do và giữ phiên bản cũ; sau bàn giao bên giao không thể tự sửa thành phần đã chuyển trách nhiệm.
- [ ] Sự kiện ngoại tuyến đến muộn được đối chiếu theo trạng thái hiện tại, không chèn ngầm vào ảnh chụp đã chốt.
- [ ] Bàn giao lưu bên giao/nhận, địa điểm/thời điểm, mức kiểm tra và phiên bản; quét cha không sinh bằng chứng quét trực tiếp con.
- [ ] Nhận thiếu/thừa tạo hồ sơ có người xử lý, giữ tập kỳ vọng; điều kiện kết thúc không che kiện chưa được giải thích.
- [ ] Báo cáo vận đơn nhiều kiện phản ánh phần đã gom/đã đóng và COD tham chiếu không cộng lặp; gom không sinh tiền thực thu hoặc kết quả giao thành công.
- [ ] Bảng kê nội bộ và quyền tra cứu chỉ hiển thị dữ liệu cần cho công việc, không mặc định lộ địa chỉ, số điện thoại hoặc tiền thu hộ cho mọi người quét.

## Tài liệu tham khảo

- [GS1 General Specifications — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): tra phần định danh đơn vị logistics bằng SSCC và mã vạch để phân biệt mã đơn vị gom với mã hàng/kiện theo thiết kế áp dụng. Mã HU trong bài là mã minh họa nội bộ, không được coi là SSCC đạt chuẩn.
- [GS1 EPCIS — Electronic Product Code Information Services](https://www.gs1.org/standards/epcis): tra sự kiện tổng hợp/tách thành phần, quan hệ cha–con, thời điểm sự kiện và dữ kiện truy vết qua các điểm vận hành; dùng làm tham chiếu khi đặc tả nhật ký gom và tháo dỡ.
- [GS1 Logistic Label Guideline — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): tìm hướng dẫn nhãn logistics và SSCC để đối chiếu nội dung nhãn với đơn vị logistics, dữ liệu bàn giao và quy trình quét. Hướng dẫn nhãn không thay quy định nội bộ về sức chứa, quyền mở lại hay trách nhiệm xác minh thiếu hàng.
