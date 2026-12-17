# Phân biệt ghi chú khách mua với hướng dẫn xử lý nội bộ

> Trọng tâm bài học: phân loại lời nhắn khách mua, hướng dẫn nội bộ và phản hồi gửi khách theo nguồn, phạm vi, quyền xem và kết quả thực hiện.
> Nguyên tắc chính: văn bản giải thích ý định; dữ liệu nghiệp vụ đã được xác nhận mới quyết định giá, ưu đãi, giữ tồn, trạng thái và tiền hoàn.

## Mục tiêu học tập

Sau bài học, người học cần làm được:

- Tách ghi chú khách mua, phản hồi công khai của người bán và hướng dẫn xử lý nội bộ.
- Gắn đúng phạm vi: giỏ hàng, toàn đơn, dòng hàng, kiện giao hoặc yêu cầu đổi trả.
- Phân biệt lời nhắn tự do với lựa chọn dịch vụ, cam kết đã chấp thuận và lệnh thay đổi đơn.
- Xác định quyền xem, quyền sửa và thông tin được gửi sang kho, đơn vị vận chuyển, kênh bán.
- Viết tiêu chí nghiệm thu cho ghi chú khi đặt lại yêu cầu, tranh mua sản phẩm cuối hoặc trả một phần đơn.

## 1. Vấn đề cần giải quyết trong dữ liệu đơn hàng

Một đơn thương mại điện tử thường có nhiều đoạn văn bản ngắn: khách nhắn “đây là quà”, nhân viên ghi “kiểm tra đường may”, kho được yêu cầu “đóng thành hai kiện”, hoặc người mua viết “nếu hết màu xanh thì đổi sang màu đen”. Chúng cùng xuất hiện quanh một đơn hàng nhưng không cùng ý nghĩa, quyền quyết định hoặc người được xem.

Nếu gom tất cả vào một trường `note`, hệ thống có thể gửi nhận xét nội bộ cho khách, bỏ sót một yêu cầu cần xác nhận, hoặc khiến kho hiểu lời nhắn là quyền tự ý thay sản phẩm. Một lỗi phân loại tưởng nhỏ có thể làm giao sai biến thể, thu sai tiền, giữ nhầm tồn kho hay hoàn sai số tiền sau khi khách trả một phần đơn.

Bài học thuộc phạm vi phân tích nghiệp vụ thương mại điện tử. Mục tiêu không phải học cách viết ghi chú nói chung, mà là xác định đoạn thông tin nào diễn đạt mong muốn của khách, đoạn nào điều phối xử lý, ai có quyền xác nhận, và đoạn nào phải chuyển thành dữ liệu nghiệp vụ có kiểm soát.

## 2. Ba loại thông tin không nên dùng thay cho nhau

### 2.1. Ghi chú khách mua

Ghi chú khách mua là nội dung do khách hoặc người đại diện nhập để bổ sung bối cảnh và đề nghị cách phục vụ. Ví dụ: “Là quà tặng, vui lòng không ghi giá trên thiệp” hoặc “Nếu không có màu xanh, liên hệ tôi trước”.

Thông tin này có nguồn từ khách, nhưng không mặc nhiên là một thỏa thuận mà cửa hàng đã chấp nhận. Câu “giao lúc 8 giờ sáng mai” thể hiện mong muốn, chưa chứng minh rằng cửa hàng có dịch vụ và khung giờ phù hợp. Câu “giảm thêm 10%” không tạo quyền nhận ưu đãi. Câu “hủy giúp một áo” cũng chưa chứng minh một dòng hàng đã được hủy.

Trong thiết kế giao diện, cần thể hiện rõ ghi chú nào chỉ được tiếp nhận và yêu cầu nào đã được xác nhận. Không nên dùng một biểu tượng “đã lưu” để khiến khách hiểu rằng mọi nội dung tự do đều được cam kết thực hiện.

### 2.2. Hướng dẫn xử lý nội bộ

Hướng dẫn nội bộ là yêu cầu do vai trò được phép trong tổ chức phát hành cho người hoặc bộ phận xử lý. Ví dụ: “Nhân viên đóng gói kiểm tra khóa kéo của dòng L2 trước khi niêm phong”. Nó có thể xuất phát từ một ghi chú của khách đã được kiểm tra, hoặc từ quy trình vận hành không liên quan đến ghi chú khách.

Hướng dẫn chỉ có hiệu lực trong phạm vi quyền của người phát hành. Nhân viên chăm sóc khách hàng có thể yêu cầu kiểm tra bao bì theo chính sách, nhưng không vì có quyền viết ghi chú mà được tự ý tăng số lượng xuất kho, đổi người nhận hay phê duyệt hoàn tiền vượt quyền.

“Nội bộ” là quy tắc giới hạn người xem, không phải cách bỏ qua trách nhiệm giải trình. Nội dung vẫn cần lịch sử, lý do và cách xử lý phù hợp khi có khiếu nại. Không ghi nhận xét xúc phạm hoặc dữ liệu nhạy cảm không cần thiết chỉ vì khách không thấy trường này trên trang đơn hàng.

### 2.3. Phản hồi hoặc thông báo gửi khách

Thông báo gửi khách là loại riêng, chẳng hạn: “Cửa hàng đã xác nhận gói quà miễn phí cho hai áo; thời gian giao vẫn theo lựa chọn khi đặt hàng”. Nó không nên là bản sao toàn bộ ghi chú nội bộ.

| Loại thông tin | Ai thường tạo | Mục đích chính | Mặc định có cho khách xem? | Có tự đổi đơn không? |
|---|---|---|---|---|
| Ghi chú khách mua | Khách hoặc nhân viên nhập hộ có ghi nguồn | Diễn đạt mong muốn, bối cảnh | Có, theo phạm vi tài khoản/đơn được phép | Không |
| Yêu cầu cần quyết định | Được tách từ lời nhắn hoặc thao tác yêu cầu | Chờ kiểm tra khả năng đáp ứng | Hiện nội dung và trạng thái phù hợp | Chỉ sau bước nghiệp vụ được phép |
| Hướng dẫn nội bộ | Nhân viên có quyền | Điều phối thực hiện | Không mặc định | Không thay thế lệnh nghiệp vụ |
| Phản hồi cho khách | Nhân viên hoặc hệ thống được phép | Xác nhận, từ chối hoặc làm rõ | Có | Phản ánh kết quả; không phải bằng chứng duy nhất về thay đổi |
| Dữ liệu nghiệp vụ | Luồng đặt hàng, thanh toán, đổi trả được kiểm soát | Xác lập số lượng, giá, trạng thái | Theo quyền của từng trường | Là nguồn cho xử lý tương ứng |

Ví dụ, “được hoàn 216.000 đồng” trong ghi chú nội bộ không tạo ra giao dịch hoàn tiền. Quyết định hoàn cần gắn với dòng hàng đủ điều kiện, số lượng được nhận trả, số tiền tính toán và bước phê duyệt theo chính sách.

## 3. Nguồn, phạm vi và người xem là ba trục độc lập

### 3.1. Nguồn tạo không đồng nghĩa với đối tượng được xem

Một nhân viên có thể nhập hộ lời nhắn của khách trong cuộc gọi. Nguồn nội dung vẫn là khách, còn người nhập là nhân viên. Nếu chỉ lưu `created_by = employee`, đội kho có thể hiểu nhầm đó là quyết định nội bộ đã được duyệt.

Nên thể hiện được tối thiểu: ai nhập, nhập thay ai nếu có, kênh tiếp nhận, thời điểm và loại nội dung. Không giả mạo tài khoản khách khi nhân viên nhập hộ. Khi chuyển lời nhắn thành hướng dẫn, tạo bản ghi có liên kết tới nguồn thay vì thay tên tác giả hoặc sửa mất bản gốc.

Ngược lại, ghi chú do khách tạo không đồng nghĩa với quyền gửi nguyên văn sang mọi bên. Khách có thể vô tình viết thông tin riêng tư trong lời nhắn. Kho chỉ cần biết cách đóng gói; đơn vị vận chuyển chỉ cần phần hướng dẫn giao phù hợp; không bên nào mặc nhiên cần toàn bộ cuộc trao đổi.

### 3.2. Phạm vi phải trả lời “áp dụng cho cái gì?”

| Phạm vi | Ví dụ hợp lý | Sai sót khi thiếu phạm vi |
|---|---|---|
| Giỏ hàng | “Tôi muốn gói quà” trước khi chọn dịch vụ | Tưởng lựa chọn đã được mua hoặc được chấp thuận |
| Toàn đơn | “Liên hệ trước nếu phải tách giao” | Áp dụng cho một đơn khác của cùng khách |
| Dòng đơn | “Áo màu xanh, dòng L1, gói riêng hai chiếc” | Áp dụng nhầm cho túi ở dòng L2 |
| Đơn vị số lượng trong dòng | “Một trong hai chiếc áo có thiệp riêng” | Không biết chiếc nào được áp dụng khi trả một chiếc |
| Kiện giao | “Kiện P2 cần bổ sung chống sốc” | Gửi hướng dẫn cho kiện P1 đã bàn giao |
| Yêu cầu đổi trả | “Trả một áo do lỗi đường may” | Diễn giải thành trả cả đơn hoặc hủy phần chưa giao |

Một dòng đơn có số lượng hai không nhất thiết có hai mã đơn vị riêng. Nếu nghiệp vụ cần theo dõi gói quà hoặc đổi trả tới từng chiếc, phải xác định cách phân biệt: số lượng áp dụng, mã đơn vị, hoặc phân bổ vào từng kiện. Không dựa vào thứ tự hiển thị trên màn hình vì thứ tự có thể thay đổi.

### 3.3. Phạm vi người xem phải chỉ rõ hệ thống đích

Nhãn “cho vận hành” quá rộng. Một hướng dẫn có thể dành riêng cho kho, không dành cho đối tác giao hàng; một phản hồi phù hợp với người mua có thể không phù hợp để in lên kiện gửi cho người nhận quà.

Cần xác định các đầu ra như trang đơn của khách, màn hình chăm sóc khách hàng, phiếu soạn hàng, phiếu đóng gói, nhãn vận chuyển, thông báo thư điện tử, bản xuất dữ liệu và thông điệp gửi đối tác. Mỗi đầu ra có danh sách trường được phép đưa ra, thay vì lấy tất cả trường ghi chú rồi hy vọng nơi nhận tự lọc.

## 4. Từ lời nhắn đến hành động: không nhảy qua bước quyết định

Một luồng xử lý có thể được mô tả như sau:

```mermaid
flowchart TD
    A[Khách gửi ghi chú] --> B[Lưu nguồn và phạm vi]
    B --> C{Có yêu cầu cần quyết định?}
    C -->|Không| D[Hiển thị cho đúng người xử lý]
    C -->|Có| E[Tạo yêu cầu liên kết ghi chú]
    E --> F[Kiểm tra chính sách, tồn kho, thời điểm và quyền]
    F --> G{Có thể đáp ứng?}
    G -->|Không| H[Thông báo từ chối hoặc phương án khác]
    G -->|Cần làm rõ| I[Chờ khách xác nhận]
    G -->|Có| J[Thực hiện bước nghiệp vụ nếu cần]
    J --> K[Tạo hướng dẫn nội bộ có phạm vi]
    K --> L[Ghi nhận thực hiện và phản hồi phù hợp]
```

Không phải ghi chú nào cũng cần sinh yêu cầu riêng. “Cảm ơn cửa hàng” có thể chỉ được lưu làm lời nhắn. Nhưng yêu cầu ảnh hưởng tới sản phẩm, giá, thời gian cam kết, địa chỉ hoặc tiền hoàn cần được nhận diện để không chìm trong một ô văn bản.

Có thể dùng bộ trạng thái yêu cầu minh họa: `RECEIVED`, `NEEDS_CLARIFICATION`, `ACCEPTED`, `REJECTED`, `WITHDRAWN`. Đây là trạng thái của yêu cầu, không phải trạng thái đơn hàng. `ACCEPTED` cũng cần được định nghĩa: chấp nhận yêu cầu để thực hiện hay đã thực hiện xong? Nếu dùng theo nghĩa đã chấp nhận, phải có kết quả thực hiện riêng để tránh báo hoàn thành quá sớm.

Hướng dẫn nội bộ có thể có trạng thái riêng như `ACTIVE`, `SUPERSEDED`, `COMPLETED`, `CANCELLED`. Một hướng dẫn hoàn thành không tự chuyển đơn sang “đã giao”; một yêu cầu bị từ chối không tự hủy đơn.

### 4.1. Trường hợp không cần thay đổi đơn

Khách ghi “không kèm thiệp quảng cáo”; quy trình cho phép loại bỏ thiệp này miễn phí, không ảnh hưởng chứng từ bắt buộc. Nhân viên xác nhận yêu cầu, tạo hướng dẫn đóng gói và kho ghi nhận đã thực hiện. Không cần sửa giá, số lượng hoặc tồn kho.

Cần phân biệt thiệp quảng cáo với chứng từ cần cung cấp. Không diễn giải “đừng in giá vì là quà” thành quyền bỏ toàn bộ chứng từ hoặc che giấu thông tin giao dịch. Nếu có cách gửi chứng từ riêng cho người mua, thực hiện theo luồng và chính sách tương ứng.

### 4.2. Trường hợp bắt buộc đi qua luồng nghiệp vụ

Khách ghi “đổi chiếc áo màu xanh sang màu đen cùng giá”. Dù giá niêm yết bằng nhau, hai biến thể có tồn kho khác nhau. Hệ thống phải xác nhận lại biến thể, khả năng giữ hàng, quyền dùng ưu đãi và điều kiện thời điểm sửa đơn. Sau khi thay đổi thành công, mới phát hành hướng dẫn mới cho kho.

Không cho phép kho đổi biến thể chỉ từ câu chữ. Nếu thao tác đổi thất bại do hết màu đen, dòng đơn phải tiếp tục phản ánh biến thể hiện hành, không hiển thị “đã đổi” dựa trên trạng thái đọc ghi chú.

### 4.3. Trường hợp chỉ là đề nghị, chưa phải cam kết

Khách ghi “giao trước 9 giờ”. Nếu lựa chọn vận chuyển hiện tại không có khung giờ cam kết, hệ thống có thể chuyển thành yêu cầu cần xác minh. Không đổi ngày hẹn trên đơn, không thu thêm phí và không thông báo “đã xác nhận” trước khi có đủ điều kiện.

Nếu cửa hàng đề xuất một dịch vụ có phí, cần cho khách thấy phương án, tổng tiền mới và bước xác nhận phù hợp. Nội dung trong ghi chú không thay cho quyền chấp nhận khoản thu mới.

## 5. Hợp đồng dữ liệu tối thiểu cho một bản ghi ghi chú

Mô hình dưới đây là gợi ý phân tích, không bắt buộc tên bảng hay công nghệ. Điểm quan trọng là tách được ý nghĩa thay vì lưu mọi thứ trong `order.note`.

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| `annotation_id` | Định danh ổn định của bản ghi |
| `order_id` | Đơn được gắn nội dung |
| `kind` | Ghi chú khách, hướng dẫn nội bộ hoặc phản hồi gửi khách |
| `scope_type`, `scope_id` | Toàn đơn, dòng hàng, kiện hoặc yêu cầu đổi trả cụ thể |
| `applies_to_quantity` | Số lượng chịu tác động khi phạm vi là một phần dòng |
| `source_type` | Khách, nội bộ, đối tác hoặc hệ thống |
| `created_by`, `on_behalf_of` | Người nhập thực tế và bên được đại diện nếu có |
| `body` | Nội dung văn bản, được xử lý như dữ liệu, không như lệnh hệ thống |
| `audience_policy` | Tập đối tượng/đầu ra được phép xem theo quy tắc đã định |
| `source_annotation_id` | Liên kết nguồn khi tạo hướng dẫn hoặc phản hồi từ ghi chú |
| `related_request_id` | Yêu cầu cần quyết định hoặc thay đổi nghiệp vụ có liên quan |
| `revision`, `supersedes_id` | Phiên bản hoặc bản bị thay thế |
| `created_at`, `effective_at` | Thời điểm ghi nhận và thời điểm bắt đầu áp dụng |
| `execution_state` | Nếu là hướng dẫn: đang áp dụng, thay thế, hoàn thành, hủy |

Không cần có giá trị cho mọi trường ở mọi loại. Một lời cảm ơn không cần trạng thái thực hiện. Một hướng dẫn đóng gói cho kiện P2 phải chỉ rõ kiện; một yêu cầu trả một áo phải có dòng và số lượng phù hợp.

Nên tách `created_at` với thời điểm khách thực sự nói trong trường hợp nhập lại sau cuộc gọi. Không sửa lùi lịch sử để làm như hướng dẫn đã tồn tại trước khi kho bàn giao hàng.

Ví dụ cấu trúc minh họa, dùng mã giả và không có thông tin cá nhân thật:

```json
{
  "annotation_id": "N-021",
  "order_id": "O-2601",
  "kind": "CUSTOMER_NOTE",
  "scope_type": "ORDER_LINE",
  "scope_id": "L1",
  "applies_to_quantity": 2,
  "source_type": "CUSTOMER",
  "created_by": "CUSTOMER-01",
  "body": "Hai áo là quà, vui lòng gói riêng nếu cửa hàng hỗ trợ miễn phí.",
  "audience_policy": "BUYER_AND_AUTHORIZED_SERVICE",
  "revision": 1
}
```

Từ ghi chú này có thể tạo yêu cầu `REQ-021`. Nếu chính sách gói miễn phí phù hợp và nhân viên có quyền xác nhận, hệ thống lưu quyết định, rồi tạo hướng dẫn `N-022` cho kho có `source_annotation_id = N-021`. Không đổi `N-021.kind` thành `INTERNAL_INSTRUCTION`, vì làm vậy sẽ mất phân biệt giữa lời khách và quyết định của cửa hàng.

Các giá trị như `BUYER_AND_AUTHORIZED_SERVICE` cần được định nghĩa bằng ma trận quyền thực tế. Tên nhãn không tự thực thi việc bảo vệ dữ liệu.

## 6. Quy tắc phân quyền và phát hành nội dung

### 6.1. Ma trận quyền minh họa

Giả sử cửa hàng có các vai trò sau và chỉ áp dụng trong đơn/địa điểm họ được giao:

| Thao tác | Người mua | Chăm sóc khách hàng | Kho | Đối tác vận chuyển |
|---|---|---|---|---|
| Xem ghi chú khách trên đơn | Đơn của mình | Có quyền theo nhiệm vụ | Phần cần cho xử lý | Chỉ hướng dẫn giao được chọn lọc |
| Thêm ghi chú khách | Theo mốc cho phép | Nhập hộ có ghi nguồn | Không nhập thay khách | Không |
| Tạo hướng dẫn đóng gói | Không | Theo phạm vi được cấp | Theo quyền điều phối kho | Không |
| Xem ghi chú đánh giá nội bộ của bộ phận khác | Không | Chỉ khi có quyền phù hợp | Không mặc định | Không |
| Xác nhận đã đóng gói theo hướng dẫn | Không | Không tự đánh dấu thay kho | Người được phân công | Không |
| Xác nhận khoản hoàn | Không qua ghi chú | Chỉ qua luồng có quyền | Không | Không |

Đây là ví dụ thiết kế, không phải mặc định chung cho mọi doanh nghiệp. BA phải chốt quyền theo quy trình thực tế, đặc biệt khi nhiều người bán hoặc nhiều kho cùng dùng nền tảng. Nhân viên người bán A không được thấy ghi chú của người bán B chỉ vì cùng một giỏ thanh toán.

### 6.2. Ba kiểm tra trước khi đưa ghi chú ra ngoài

1. **Nội dung có cần thiết không?** Đơn vị vận chuyển có thể cần “liên hệ trước khi giao”, không cần nhận xét xử lý hoàn tiền nội bộ.
2. **Đã được phép chia sẻ cho đích này chưa?** Phiếu đóng gói có thể nằm trong hộp mà người nhận quà mở; không coi phiếu này là màn hình nội bộ chỉ vì được in ở kho.
3. **Có bản rút gọn hoặc trường cấu trúc phù hợp hơn không?** Ưu tiên gửi khung giờ đã xác nhận hoặc cờ gói quà thay vì cả đoạn hội thoại chứa thông tin không liên quan.

Không cần sao chép dữ liệu nhạy cảm vào ghi chú nếu đã có trường được bảo vệ và quy trình truy cập tương ứng. Nếu phát hiện nội dung không phù hợp, xử lý theo quy trình che/xóa được phép, đồng thời bảo đảm lịch sử và thời hạn lưu giữ theo chính sách áp dụng. Không dùng “không cho khách xem” thay cho một chính sách lưu dữ liệu.

### 6.3. Các kênh thường làm rò nội dung nội bộ

- Thư xác nhận dùng mẫu `all_notes` thay vì chỉ lấy nội dung được phát hành cho khách.
- Ứng dụng người mua nhận đầy đủ dữ liệu rồi chỉ ẩn nội bộ bằng giao diện.
- Bản CSV gửi người bán chứa ghi chú của kho hoặc người bán khác.
- Phiếu soạn hàng có nhận xét nội bộ nhưng được đặt luôn vào hộp hàng.
- Thông điệp đồng bộ sang kênh bán dùng nhầm trường “buyer message”.
- Kết quả tìm kiếm, thông báo đẩy hoặc nhật ký lỗi chứa nguyên văn nội dung không cần thiết.

Tiêu chí nghiệm thu phải kiểm tra dữ liệu thật sự được trả về hoặc phát hành, không chỉ việc cột có xuất hiện trên màn hình hay không.

## 7. Sản phẩm mẫu: từ lời nhắn đến đóng gói và hoàn một phần đơn

### 7.1. Dữ kiện đã chốt

Đây là tình huống học tập độc lập. Đơn O-2601 dùng VND, có một khoản giảm trên hàng hóa được phân bổ theo tỷ lệ giá trị trước giảm; không có làm tròn phát sinh trong các số dưới đây. Phí vận chuyển không tham gia giảm giá. Chính sách giả định của tình huống: khi trả một phần hàng đủ điều kiện, hoàn giá trị hàng thực trả của phần được nhận trả; không hoàn phí vận chuyển cho trường hợp này; không có phí xử lý đổi trả.

| Dòng | Hàng | Số lượng | Đơn giá trước giảm | Thành tiền trước giảm | Giảm phân bổ | Hàng thực trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Áo xanh, cỡ M | 2 | 240.000 | 480.000 | 48.000 | 432.000 |
| L2 | Túi vải | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | | 3 | | 680.000 | 68.000 | 612.000 |

Phí vận chuyển là 30.000 đồng, tổng phải thanh toán là `612.000 + 30.000 = 642.000 đồng`. Mỗi áo của L1 có giá trị hàng thực trả 216.000 đồng. Cách phân bổ này đã được xác nhận và lưu trong dữ liệu đơn.

Khách ghi tại dòng L1: “Hai áo là quà, gói riêng giúp tôi; nếu được thì giảm thêm 10%”. Chính sách cửa hàng cho phép gói riêng miễn phí nhưng không có chương trình giảm thêm phù hợp.

### 7.2. Tách ý định và kết quả

| Thành phần lời nhắn | Phân loại | Kết quả xử lý đúng |
|---|---|---|
| Hai áo là quà | Bối cảnh, phạm vi L1 số lượng 2 | Chuyển thông tin cần thiết cho đóng gói |
| Gói riêng giúp tôi | Yêu cầu có thể chấp nhận theo chính sách | Xác nhận gói miễn phí; tạo hướng dẫn cho kho |
| Giảm thêm 10% | Đề nghị ưu đãi | Từ chối hoặc giải thích không đủ điều kiện; không sửa giảm giá |

Tổng phải trả vẫn là 642.000 đồng. Không thêm dòng phí gói quà, không tự tăng giảm giá và không tạo quyền dùng mã ưu đãi từ lời nhắn. Phản hồi cho khách nên nêu rõ hai phần khác nhau: đã xác nhận gói riêng miễn phí, không áp dụng giảm thêm.

Hướng dẫn nội bộ có thể là: “L1, số lượng 2: gói riêng từng áo; không kèm thiệp quảng cáo; không thay đổi sản phẩm hoặc số lượng”. Chỉ hướng dẫn cần thiết được in lên phiếu đóng gói nội bộ phù hợp. Không đưa nhận xét thương lượng giá của nhân viên lên thiệp cho người nhận.

### 7.3. Khách trả một áo sau khi nhận

Khách gửi ghi chú “trả một áo, hoàn giúp 240.000”. Đây là đề nghị về yêu cầu trả hàng, không phải số tiền đã được duyệt. Sau khi luồng trả hàng xác nhận một áo L1 đủ điều kiện và đã nhận trả, số tiền hàng được hoàn theo giả định đã nêu là:

`1 × 216.000 = 216.000 đồng`.

Không hoàn theo đơn giá trước giảm 240.000 đồng, không hoàn cả L1 là 432.000 đồng, không hoàn 30.000 đồng phí vận chuyển trong tình huống này. Phần tiền còn được giữ lại sau khoản hoàn là `642.000 - 216.000 = 426.000 đồng`, gồm áo còn lại 216.000, túi 180.000 và vận chuyển 30.000.

Ghi chú cũ “hai áo là quà” vẫn mô tả thời điểm đặt hàng. Nó không làm tăng số lượng trả thành hai. Hướng dẫn kiểm nhận trả hàng cần gắn với yêu cầu trả mới, dòng L1 và số lượng một; không tái dùng hướng dẫn đóng gói lúc xuất hàng như thể đó là lệnh nhập lại tồn kho.

Nếu chính sách thực tế có thu hồi ưu đãi, hoàn phí vận chuyển hay xử lý gói quà có phí, cần biểu diễn và tính qua quy tắc tương ứng. Không tự áp dụng những thay đổi này chỉ vì nhân viên gõ thêm câu trong ghi chú.

### 7.4. Hồ sơ đầu ra hoàn chỉnh để bàn giao và nghiệm thu

Tiếp tục đúng đơn O-2601, không cộng thêm một đơn hay khoản thu khác. Bổ sung giả định để theo dõi đầu-cuối: yêu cầu đặt hàng có khóa CK-2601; hệ thống đã giữ L1 số lượng 2 và L2 số lượng 1, sau đó thu thành công 642.000 đồng. Kiện P1 chứa cả hai áo L1; kiện P2 chứa túi L2. Mỗi bước dưới đây phải có bản ghi kết quả, không chỉ có một câu ghi chú “đã xử lý”.

| Bước và đầu vào | Bản ghi đầu ra bắt buộc | Bất biến phải giữ |
|---|---|---|
| 1. Chốt giỏ với CK-2601 và lời nhắn ở mục 7.1 | Một đơn O-2601; ảnh chụp giá/giảm của L1, L2; ghi chú khách CN-2601-1 gắn L1 số lượng 2, có người nhập và nguồn khách | Đặt lại cùng khóa và cùng dữ liệu trả cùng đơn; không giữ thêm hàng, thu thêm tiền hoặc nhân đôi ghi chú |
| 2. Nhân viên có quyền tách hai đề nghị | RQ-PACK-2601 được ACCEPTED vì hỗ trợ miễn phí; RQ-DISC-2601 bị REJECTED vì không đủ điều kiện; cả hai liên kết CN-2601-1 | Không sửa CN-2601-1 thành lời quyết định của cửa hàng; tổng vẫn 642.000 |
| 3. Phát hành cho đúng nơi | Hướng dẫn IN-PACK-2601-1 phiên bản 1 cho kho phụ trách P1, L1 số lượng 2; phản hồi riêng cho người mua xác nhận gói miễn phí và không giảm thêm | P2 không nhận hướng dẫn gói áo; đối tác giao không nhận nội dung thương lượng giá hoặc nhận xét nội bộ |
| 4. Kho hoàn thành và bàn giao | Bằng chứng công việc ghi người thực hiện, phiên bản 1, P1, L1 số lượng 2 và kết quả gói riêng; dữ liệu xuất/giao chuyển qua luồng giao nhận | Đã đọc không phải đã gói; đã gói không phải đã giao; giữ hàng được xử lý qua xuất/giao, không qua ghi chú |
| 5. Khách nhận rồi trả một áo theo mục 7.3 | RR-2601-1 gắn L1 số lượng 1, kết quả kiểm nhận đủ điều kiện; quyết định hoàn RF-2601-1 số tiền 216.000; trạng thái ban đầu chờ kết quả hoàn | Không lấy 240.000 khách gõ làm căn cứ; không nhập lại tồn chỉ từ lời nhắn, mà theo kết quả kiểm nhận và quy tắc hàng trả |
| 6. Xác nhận kết quả hoàn thực tế | RF-2601-1 thành công khi có xác nhận từ luồng thanh toán; liên kết số tiền, yêu cầu trả và giao dịch thu; phản hồi phù hợp cho người mua | Tổng hoàn thành công của ca là 216.000; tiền còn giữ 426.000; không sửa ảnh chụp giá/giảm lúc đặt đơn |

**Các đầu ra nội dung đã chọn lọc ở bước 3:**

- Người mua: “Đã xác nhận gói riêng miễn phí hai áo L1. Đề nghị giảm thêm không đủ điều kiện; tổng đơn vẫn 642.000 đồng.” Không trả kèm trường nội bộ rồi giấu bằng giao diện.
- Kho P1: “O-2601 / L1 / số lượng 2 / P1 / phiên bản 1: gói riêng từng áo; không thay sản phẩm, không tăng số lượng.” Người kiểm nhận ghi kết quả trên đúng công việc này.
- Kho P2: không có hướng dẫn gói áo vì P2 chỉ chứa L2. Vẫn có dữ liệu soạn túi theo dòng L2, không bỏ cả công việc của P2.
- Đối tác vận chuyển: dùng trường giao nhận có cấu trúc đã được xác nhận; tình huống không có chỉ dẫn giao đặc biệt nên không gửi thêm văn bản từ CN-2601-1 hoặc IN-PACK-2601-1. Phiếu nằm trong hộp là đầu ra cho người nhận, không phải bản sao phiếu công việc nội bộ.

**Bộ nghiệm thu Given–When–Then cho hồ sơ mẫu:**

| Mã | Given — điều kiện | When — thao tác | Then — kết quả và bằng chứng |
|---|---|---|---|
| SP01 | Đơn đã thu 642.000, gói miễn phí được chấp nhận, giảm thêm bị từ chối | Phát hành hướng dẫn và phản hồi | Có hai kết quả đề nghị riêng, một hướng dẫn cho P1/L1/số lượng 2; tổng và phân bổ giảm không đổi |
| SP02 | O-2601 đã tạo với CK-2601 | Gửi lại chính xác cùng yêu cầu | Nhận lại O-2601; số đơn, số giữ tồn, số thu và số ghi chú không tăng |
| SP03 | P1 đã bàn giao với hướng dẫn phiên bản 1 hoàn thành | Khách gửi “không gói riêng nữa” | Lưu yêu cầu mới nếu được phép tiếp nhận; không sửa ngược bằng chứng phiên bản 1, không thông báo đã đổi cách gói của kiện đã bàn giao |
| SP04 | RR-2601-1 đã giữ quyền hoàn 216.000 và RF-2601-1 đang chờ kết quả | Nhân viên gửi lại cùng thao tác hoàn | Trả kết quả hiện có của RF-2601-1; không tạo khoản hoàn thứ hai, không coi “đang chờ” là thất bại hoặc đã trả tiền cho khách |

**Vì sao chọn thiết kế này?**

1. Tách đề nghị gói và đề nghị giảm vì khả năng đáp ứng khác nhau; một trạng thái chung “ghi chú được chấp nhận” sẽ khiến khách tưởng cả mức giảm đã được duyệt.
2. Giữ nguồn CN-2601-1 và tạo IN-PACK-2601-1 riêng vì lời khách, người phê duyệt và người thực hiện là các trách nhiệm khác nhau; liên kết nguồn vẫn cho phép truy vết khi khiếu nại.
3. Chọn lọc theo từng đầu ra và kiện vì kho cần chỉ dẫn đúng hàng, còn người mua, người nhận quà và đối tác giao không có cùng nhu cầu hoặc quyền xem.
4. Tách lời nhắn trả hàng khỏi quyền hoàn và giao dịch hoàn vì chỉ một áo đủ điều kiện; giá trị phải dùng là 216.000 thực trả chứ không phải 240.000 trước giảm.

**Nhánh biên khi hoàn đang chờ:** trong ví dụ, quyền hoàn cho cùng một áo đã được RR-2601-1 giữ thì không cấp tiếp cho yêu cầu khác của chính áo đó. Khi kiểm tra hạn mức, phải tính cả số lượng/số tiền đã hoàn thành công lẫn phần đang được giữ cho xử lý chờ; không chỉ cộng các giao dịch thành công. Nếu kết quả chưa rõ, đối soát theo RF-2601-1 trước khi cho phép thử lại qua luồng có kiểm soát; chỉ giải phóng phần giữ khi xác nhận thao tác cũ không còn có thể thành công. Áo thứ hai vẫn là đơn vị khác, còn quyền yêu cầu trả theo chính sách; không được dùng mức còn lại của cả L1 để hoàn hai lần cho áo thứ nhất. Những quy tắc này là đầu ra đặc tả của tình huống, không phải khả năng mặc định được bảo đảm bởi tên trường ghi chú của một nền tảng.

## 8. Chỉnh sửa, phiên bản và xung đột khi đơn đang xử lý

### 8.1. Lời nhắn mới không được âm thầm sửa lịch sử

Khách gửi “không cần gói riêng nữa” sau khi kho đã xem hướng dẫn cũ. Nếu ghi đè nội dung ban đầu, hệ thống mất căn cứ để biết kho đã làm theo bản nào. Cách phù hợp là lưu phiên bản hoặc bản ghi bổ sung, có thời điểm và quan hệ thay thế.

Cần phân biệt ba mốc:

- Nội dung đã được lưu.
- Yêu cầu thay đổi đã được chấp nhận.
- Người xử lý đã nhận và thực hiện bản hướng dẫn mới.

Khách có thể được phép gửi lời nhắn sau mốc khóa sửa đơn, nhưng giao diện phải nói rõ đây là yêu cầu chờ xem xét. Không báo “đã cập nhật yêu cầu đóng gói” nếu hàng đã đóng xong và chưa ai xác nhận khả năng thay đổi.

### 8.2. Khóa sửa không chỉ dựa vào trạng thái thanh toán

Một đơn chưa thanh toán có thể đã được giữ hàng trong khoảng thời gian hợp lệ; một đơn đã thanh toán có thể chưa soạn; một đơn đang vận chuyển thường không còn sửa được cách đóng gói. Quyền sửa ghi chú và khả năng đáp ứng cần dựa vào mốc nghiệp vụ liên quan, không dùng duy nhất cờ “đã trả tiền”.

Ví dụ quy tắc giả định cho cửa hàng:

| Mốc xử lý | Khách gửi bổ sung | Tác dụng ngay với hướng dẫn kho |
|---|---|---|
| Trước khi đặt đơn | Sửa ghi chú giỏ hàng | Chưa có hướng dẫn đơn chính thức |
| Đặt đơn xong, chưa nhận soạn | Được gửi yêu cầu sửa | Sau khi được chấp nhận và phát hành |
| Kho đang soạn/đóng gói | Được đề nghị, cần kiểm tra | Không tự ghi đè công việc đang thực hiện |
| Đã bàn giao vận chuyển | Có thể tiếp nhận liên hệ | Không sửa ngược hướng dẫn đóng gói đã hoàn tất |
| Có yêu cầu trả hàng | Gửi trong phạm vi yêu cầu trả | Không sửa lịch sử giao ban đầu |

### 8.3. Hai người sửa cùng lúc

Giả sử nhân viên A mở bản 3, nhân viên B đã phát hành bản 4 “gói riêng từng áo”. A gửi nội dung dựa trên bản 3 “đóng chung”. Hệ thống cần phát hiện phiên bản cũ và yêu cầu xem lại, thay vì để thao tác đến sau xóa bản mới mà không cảnh báo.

Một quyết định ưu tiên phải có người chịu trách nhiệm và căn cứ. Không định nghĩa chung rằng “ghi chú mới nhất luôn thắng”, vì nội dung mới có thể do vai trò không đủ quyền hoặc phát sinh sau khi đã bàn giao.

### 8.4. Hướng dẫn mâu thuẫn với dữ liệu có cấu trúc

Nếu ghi chú nói “giao địa chỉ mới” nhưng địa chỉ giao đã xác nhận vẫn là địa chỉ cũ, không để người giao tự chọn một trong hai. Cần tiếp nhận yêu cầu đổi địa chỉ, kiểm tra điều kiện, cập nhật địa chỉ qua luồng được phép rồi thông báo kết quả.

Tương tự, hướng dẫn “xuất thêm một túi” không thắng số lượng dòng L2 là một. Phải có nghiệp vụ điều chỉnh hoặc đơn bổ sung phù hợp trước khi xuất thêm. Khi có mâu thuẫn, tạm dừng bước liên quan và chuyển người có quyền xử lý, không mặc định bỏ qua mọi ghi chú hoặc tự thực hiện theo cảm tính.

## 9. Những tình huống riêng của đặt hàng, thanh toán và giao nhận

### 9.1. Nhiều người cùng mua sản phẩm cuối

Giả sử chỉ còn một áo xanh M có thể bán. Khách A và B cùng đặt; A ghi “xin ưu tiên vì là quà”. Quy tắc giữ hàng quyết định yêu cầu nào được cấp số lượng một. Ghi chú không tạo thêm tồn, không vượt hàng đợi và không cho phép đơn không giữ được hàng chuyển sang đã xác nhận chỉ vì lời nhắn có vẻ khẩn cấp.

Nếu A không giữ được hàng, hệ thống có thể lưu yêu cầu liên hệ hoặc đề xuất biến thể khác nếu luồng cho phép. Việc đề xuất chưa phải quyền xuất biến thể khác. Bất kỳ thay đổi sản phẩm, giá hoặc quyền ưu đãi nào đều cần được xử lý và xác nhận theo quy tắc đơn hàng.

### 9.2. Khách gửi lại yêu cầu đặt hàng

Do mạng chậm, khách gửi lại cùng yêu cầu với cùng khóa chống tạo trùng. Kết quả phải tham chiếu cùng đơn, không sinh thêm ghi chú lặp dẫn tới kho tưởng có hai yêu cầu hoặc hai quà tặng.

Nếu lần gửi lại dùng cùng khóa nhưng nội dung ghi chú khác, cần chốt hợp đồng xử lý. Ví dụ của bài này: coi dữ liệu yêu cầu là đã thay đổi, trả xung đột có thể hiểu được và hướng khách dùng chức năng sửa/bổ sung ghi chú trên đơn đã tạo; không âm thầm thay nội dung đã được tiếp nhận ở lần đầu. Đây là một quy tắc minh họa, cần thống nhất với hợp đồng chống tạo trùng của nền tảng.

Ghi chú của giỏ hàng không nên tiếp tục đồng bộ tự động sang đơn sau khi đã chốt đơn. Khách sửa lời nhắn ở giỏ mới không được sửa đơn cũ hoặc lây sang đơn đặt lại. Khi chuyển giỏ thành đơn, phải xác định bản ghi chú nào được chụp lại và bản nào chỉ thuộc giỏ.

### 9.3. Thanh toán đến sau khi hết hiệu lực giữ hàng

Một thông báo thanh toán đến muộn không biến câu “cứ lấy hàng giúp tôi” thành quyền giữ lại hàng đã được giải phóng và bán cho người khác. Hệ thống cần xử lý chênh lệch theo quy tắc đơn: kiểm tra khả năng phục hồi, xác nhận phương án hoặc hoàn tiền theo luồng phù hợp.

Nhân viên có thể ghi nguyên nhân và hướng dẫn theo dõi, nhưng không đánh dấu thanh toán thành công hoặc chuyển trạng thái đơn chỉ từ một đoạn chữ. Kết quả thanh toán và số tiền hoàn phải có bằng chứng và bản ghi nghiệp vụ riêng.

### 9.4. Tách giao và đổi đối tác vận chuyển

Đơn có hai kiện; ghi chú toàn đơn “gói riêng hai áo” cần được chuyển thành hướng dẫn đúng kiện chứa L1. Không sao chép toàn bộ ghi chú sang mọi kiện. Nếu một áo ở mỗi kiện, phạm vi số lượng và xác nhận thực hiện phải theo từng kiện để không gói trùng hoặc bỏ sót.

Khi đổi đơn vị vận chuyển, phải tái tạo đầu ra được phép từ dữ liệu hiện hành và quy tắc chia sẻ. Không chuyển nguyên lịch sử nội bộ cho đối tác mới. Hướng dẫn dành cho đơn vị cũ đã được thu hồi cần được đánh dấu phù hợp, nhưng việc sửa trên nền tảng không đồng nghĩa đối tác cũ đã nhận được thông báo hủy.

## 10. Đặc tả nghiệp vụ cho ghi chú mà không biến ghi chú thành “ô thần kỳ”

Một đặc tả đủ dùng cần trả lời cụ thể những câu hỏi sau:

1. **Vị trí nhập:** trên giỏ, từng dòng, sau đặt hàng hay trong yêu cầu trả?
2. **Mục đích:** chỉ cung cấp bối cảnh hay có thể đề nghị thay đổi cần quyết định?
3. **Nguồn:** khách tự nhập, nhân viên nhập hộ, dữ liệu nhập từ kênh bán hay nội bộ?
4. **Phạm vi:** toàn đơn hay chính xác dòng, số lượng, kiện, lần trả nào?
5. **Quyền:** ai được tạo, đọc, thêm bản sửa, chấp nhận và xác nhận thực hiện?
6. **Mốc thời gian:** khi nào được sửa trực tiếp, khi nào chỉ được đề nghị, khi nào không còn khả năng đáp ứng?
7. **Tác động:** trường dữ liệu nào không bao giờ được đổi chỉ từ văn bản? Thay đổi hợp lệ phải đi qua nghiệp vụ nào?
8. **Hiển thị:** nội dung đi vào những đầu ra nào, với bản nguyên văn hay bản đã chọn lọc?
9. **Lịch sử:** làm sao biết người xử lý đã đọc/thực hiện phiên bản nào?
10. **Ngoại lệ:** xử lý ra sao nếu ghi chú mâu thuẫn, dài quá giới hạn, sai phạm vi, hoặc chứa dữ liệu không nên phát tán?

Giới hạn độ dài cần được định nghĩa theo cách hệ thống và kênh đích có thể thực thi nhất quán. Nếu biểu mẫu nhận nhiều hơn thông điệp đối tác cho phép, không cắt âm thầm phần cuối vì có thể mất chữ “không” hoặc thông tin an toàn khi giao. Cần thông báo, chọn lọc có kiểm soát hoặc dùng kênh bổ sung được phép.

Nội dung tự do phải được hiển thị như dữ liệu. Chữ trông giống lệnh, thẻ định dạng hoặc yêu cầu “bỏ qua quy tắc giá” không được thực thi như quyền quản trị. Nếu dùng công cụ tự động phân loại ghi chú, kết quả phân loại chỉ hỗ trợ đưa vào hàng đợi phù hợp; không tự phê duyệt giảm giá, thay người nhận hoặc hoàn tiền chỉ dựa vào suy đoán văn bản.

### 10.1. Sổ quy tắc mẫu

| Mã | Quy tắc | Nguồn dữ liệu quyết định |
|---|---|---|
| N01 | Lời nhắn không tự tạo quyền giảm giá | Điều kiện chương trình và phân bổ giảm đã xác nhận |
| N02 | Yêu cầu đổi biến thể phải qua bước thay đổi dòng | Biến thể, tồn giữ, giá và kết quả thay đổi |
| N03 | Nội bộ không mặc định gửi khách hoặc đối tác | Chính sách đối tượng xem và đầu ra |
| N04 | Nhập hộ phải giữ người nhập thực tế và nguồn khách | Bản ghi tác giả, kênh và thời điểm |
| N05 | Chỉ phát hành hướng dẫn trong phạm vi quyền | Vai trò, phạm vi đơn/kho/người bán |
| N06 | Hướng dẫn mới không xóa bằng chứng bản cũ | Phiên bản và quan hệ thay thế |
| N07 | Yêu cầu trả phải gắn dòng và số lượng hợp lệ | Số đã giao, đã trả, đủ điều kiện còn lại |
| N08 | Ghi chú không được tạo thêm đơn khi gửi lại | Hợp đồng chống tạo trùng của yêu cầu |
| N09 | Hoàn tiền không lấy số tiền khách gõ làm căn cứ duy nhất | Giá trị thực trả, phân bổ và quyết định hoàn |
| N10 | Xác nhận đọc không đồng nghĩa thực hiện xong | Bản ghi thực hiện với đúng phạm vi và phiên bản |

## 11. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây tiếp tục dùng dữ kiện và chính sách giả định của bài. Khi đưa vào dự án, phải thay bằng quyền, mốc khóa và chính sách thực tế đã chốt.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC01 | Khách ghi “giảm thêm 10%” vào O-2601 | Ghi nhận lời nhắn; tổng vẫn 642.000; không phát sinh ưu đãi mới |
| AC02 | Nhân viên chấp nhận gói riêng miễn phí cho L1 số lượng 2 | Có quyết định và hướng dẫn liên kết nguồn; tổng tiền không đổi |
| AC03 | Người mua mở đơn có hướng dẫn nội bộ | Chỉ nhận nội dung được phép; không nhận trường nội bộ rồi ẩn bằng giao diện |
| AC04 | Kho in phiếu cho kiện chứa L2 nhưng hướng dẫn chỉ thuộc L1 | Không đưa hướng dẫn L1 vào phạm vi công việc của kiện L2 |
| AC05 | Nhân viên nhập hộ lời khách từ cuộc gọi | Lưu nhân viên là người nhập; lưu khách là nguồn/đối tượng được đại diện phù hợp |
| AC06 | Đối tác giao nhận lấy dữ liệu giao hàng | Chỉ nhận thông tin giao được phép, không nhận trao đổi thương lượng giá nội bộ |
| AC07 | Khách đổi ghi chú giỏ sau khi giỏ đã sinh đơn | Bản ghi chú trên đơn không bị cập nhật ngầm |
| AC08 | Gửi lại nguyên yêu cầu đặt hàng với cùng khóa chống trùng | Trả cùng đơn; không tạo thêm ghi chú hoặc hướng dẫn trùng |
| AC09 | Gửi lại cùng khóa nhưng thay lời nhắn, theo hợp đồng bài học | Báo xung đột; đơn và lời nhắn ban đầu không bị ghi đè |
| AC10 | Hai khách tranh một đơn vị cuối; người thua có ghi “ưu tiên” | Ghi chú không thay đổi kết quả cấp tồn và không tạo xác nhận bán vượt tồn |
| AC11 | Khách nhắn đổi áo xanh sang đen nhưng bước đổi thất bại | Dòng vẫn là áo xanh; không phát hành hướng dẫn xuất áo đen |
| AC12 | Khách nhắn địa chỉ mới sau khi đặt | Tạo/tiếp nhận yêu cầu phù hợp; không coi văn bản là địa chỉ đã xác nhận |
| AC13 | Nhân viên A gửi bản sửa dựa trên phiên bản đã cũ | Phát hiện xung đột; giữ bản hiện hành và yêu cầu đối chiếu |
| AC14 | Khách đề nghị bỏ gói riêng khi kho đang đóng gói | Hiện trạng thái chờ kiểm tra; không báo đã đáp ứng trước xác nhận |
| AC15 | Hướng dẫn được đánh dấu đã đọc | Không tự đánh dấu đã đóng gói hoặc đã bàn giao |
| AC16 | Hướng dẫn cũ bị thay thế bằng bản mới | Vẫn truy được lịch sử và phiên bản đã thực hiện; kho thấy bản đang áp dụng |
| AC17 | Khách yêu cầu trả một áo, gõ “hoàn 240.000” | Tiếp nhận yêu cầu; không lấy 240.000 làm khoản hoàn đã duyệt |
| AC18 | Một áo L1 được nhận trả đủ điều kiện trong ví dụ | Hoàn hàng 216.000; không hoàn cả dòng và không hoàn vận chuyển trong ca này |
| AC19 | Tạo yêu cầu trả thêm vượt số lượng đủ điều kiện còn lại | Chặn hoặc chuyển xử lý ngoại lệ theo quy tắc; không cho ghi chú vượt kiểm soát số lượng |
| AC20 | Thanh toán đến muộn sau khi tồn được giải phóng | Theo luồng xử lý thanh toán muộn; lời nhắn không khôi phục tồn hoặc xác nhận giao |
| AC21 | Xuất thư, phiếu, CSV và thông điệp đối tác từ cùng đơn | Mỗi đầu ra tuân thủ danh sách trường được phép; không dùng chung toàn bộ ghi chú |
| AC22 | Nội dung dài hơn giới hạn kênh đích | Không cắt âm thầm; thông báo hoặc xử lý bằng phương án được quy định |
| AC23 | Nhân viên người bán A tìm đơn người bán B | Không truy cập được ghi chú ngoài phạm vi được cấp |
| AC24 | Nội dung tự do chứa câu “tự hoàn toàn bộ tiền” | Chỉ lưu/hiển thị như dữ liệu theo quyền; không thực hiện giao dịch hoàn |

Ngoài kết quả hiển thị, cần đối chiếu dòng đơn, số lượng giữ, phân bổ giảm, bản ghi hoàn và thông điệp đã phát hành. Một tiêu chí “ghi chú đã lưu” là chưa đủ nếu nghiệp vụ có nguy cơ đổi quyền lợi khách hàng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Một trường cho mọi loại ghi chú | Không biết đâu là lời khách, đâu là quyết định | Tách loại, nguồn, phạm vi và đối tượng xem |
| Nội bộ nghĩa là ai trong công ty cũng xem | Lộ dữ liệu ngoài nhiệm vụ hoặc giữa người bán | Quyền theo vai trò và phạm vi được giao |
| Lưu thành công nghĩa là chấp nhận yêu cầu | Khách tưởng có cam kết giờ giao/ưu đãi | Tách tiếp nhận, quyết định và thực hiện |
| Nhập hộ nhưng dùng danh tính khách | Không truy được người nhập và bối cảnh | Giữ người nhập thực tế và thông tin đại diện |
| Chuyển đổi ghi chú khách thành nội bộ bằng sửa loại | Mất nguồn của ý định ban đầu | Tạo bản mới liên kết tới bản nguồn |
| Hướng dẫn kho được phép sửa số lượng | Xuất hàng không khớp đơn và tồn | Dùng nghiệp vụ điều chỉnh trước khi xuất |
| Sao chép ghi chú toàn đơn sang mọi kiện | Trùng yêu cầu hoặc áp dụng sai hàng | Ánh xạ dòng, số lượng và kiện |
| Lấy số tiền trong lời nhắn để hoàn | Hoàn vượt thực trả hoặc bỏ qua phân bổ | Tính từ dữ liệu đơn và chính sách đã chốt |
| Bản mới nhất luôn thắng | Ghi đè quyết định hợp lệ hoặc việc đã làm | Kiểm soát phiên bản, quyền và mốc xử lý |
| Mọi ghi chú đều gửi sang đối tác | Lộ nhận xét nội bộ hoặc dữ liệu thừa | Chọn trường theo từng đầu ra |
| Ẩn nội bộ chỉ ở giao diện | Dữ liệu vẫn có trong phản hồi người mua nhận | Lọc theo quyền trước khi trả dữ liệu |
| Sửa ghi chú đơn cũ từ giỏ hàng hiện tại | Mất ảnh chụp ý định lúc đặt | Tách vòng đời giỏ và đơn |
| Dùng ghi chú để xử lý tranh mua hàng cuối | Vượt tồn hoặc ưu tiên không có căn cứ | Để quy tắc giữ tồn quyết định |
| Chỉ lưu trạng thái “đã xử lý” | Không biết ai làm gì, cho dòng nào | Lưu phạm vi, phiên bản và kết quả thực hiện |

## Bài thực hành

Các bài tập độc lập với nhau. Không cộng tiền hoặc số lượng giữa các bài. Các chính sách dưới đây chỉ dành cho tình huống học tập.

### Bài 1. Phân loại và chỉ ra điều không được tự động làm

Đơn có một dòng hai cốc xanh. Khách nhập: “Hai cốc là quà; nếu hết xanh thì lấy đỏ; nhớ hoàn tôi 20.000 vì lần trước giao trễ”. Nhân viên ghi vào cùng ô: “kiểm tra mép cốc, khách có yêu cầu bù tiền chưa được duyệt”. Kho sắp in phiếu để kèm trong hộp.

Hãy tách các ý thành loại nội dung, phạm vi và đối tượng xem; nêu những thay đổi cần đi qua nghiệp vụ riêng. Đề xuất nội dung nào không được in cho người nhận.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

- “Hai cốc là quà” là bối cảnh từ khách, phạm vi dòng hai cốc. Có thể dùng cho yêu cầu đóng gói theo chính sách.
- “Nếu hết xanh thì lấy đỏ” là đề nghị thay biến thể, không phải quyền xuất đỏ ngay. Cần kiểm tra tồn, giá, ưu đãi và luồng thay đổi hợp lệ; nếu chưa đáp ứng thì không báo đã đổi.
- “Hoàn 20.000 vì lần trước giao trễ” là yêu cầu bồi hoàn cần xác định giao dịch/đơn liên quan và thẩm quyền. Không trừ ngay khỏi đơn hiện tại hoặc tạo giao dịch hoàn.
- “Kiểm tra mép cốc” là hướng dẫn nội bộ dành cho người kiểm/đóng gói có quyền. Nên có bản ghi riêng, không trộn vào lời khách.
- “Chưa được duyệt” là trạng thái/nhận xét xử lý nội bộ. Không in nguyên văn lên phiếu kèm trong hộp. Nếu cần thông báo cho khách, tạo phản hồi rõ ràng cho người mua theo kênh phù hợp.
- Phiếu nằm trong hộp có người nhận bên ngoài xem, nên chỉ chứa thông tin đã được phép phát hành, không mặc định là phiếu nội bộ.

</details>

### Bài 2. Ghi chú đòi hoàn theo giá chưa giảm

Một đơn độc lập có ba bình giống nhau, mỗi bình trước giảm 150.000 đồng. Giảm trên hàng là 45.000 đồng, phân bổ đều 15.000 mỗi bình. Vận chuyển 25.000 đồng. Khách đã thanh toán đủ. Chính sách giả định: hoàn hàng theo giá trị thực trả của số lượng được nhận trả; không hoàn vận chuyển khi trả một phần; không phí xử lý và không thu hồi giảm giá khác.

Khách gửi “trả hai bình, hoàn 300.000”. Hai bình được xác nhận đủ điều kiện và đã nhận trả. Tính số tiền hàng hoàn, số tiền còn giữ lại từ khoản đã thu và chỉ ra vai trò của lời nhắn.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Tổng trước giảm là `3 × 150.000 = 450.000`. Hàng thực trả là `450.000 - 45.000 = 405.000`. Tổng đã thanh toán gồm vận chuyển là `405.000 + 25.000 = 430.000 đồng`.

Mỗi bình thực trả `150.000 - 15.000 = 135.000`. Hoàn hai bình là `2 × 135.000 = 270.000 đồng`. Còn giữ lại `430.000 - 270.000 = 160.000`, gồm bình còn lại 135.000 và vận chuyển 25.000.

Lời nhắn xác định mong muốn trả hai bình và số tiền khách đề nghị. Số tiền 300.000 không phải khoản được duyệt. Yêu cầu trả cần gắn đúng dòng, số lượng hai và kết quả kiểm nhận; giao dịch hoàn được tạo qua luồng có quyền với số tiền 270.000 theo giả định bài.

</details>

### Bài 3. Gửi lại yêu cầu và đổi ghi chú khi kho đã nhận việc

Giả sử hợp đồng chống tạo trùng của cửa hàng giống mục 9.2. Lần đầu khách tạo đơn với khóa K-17 và ghi “gói riêng”. Hệ thống tạo O-701, hướng dẫn phiên bản 1 đã được kho nhận soạn. Do màn hình chờ lâu, khách gửi lại K-17 nhưng thay ghi chú thành “đóng chung”. Cùng lúc, nhân viên mở bản cũ và muốn đổi hướng dẫn.

Hãy nêu kết quả xử lý lần gửi lại, cách khách đề nghị sửa hợp lệ, và bằng chứng cần có trước khi thông báo “đã đổi sang đóng chung”.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Lần gửi lại có cùng khóa nhưng khác dữ liệu nên báo xung đột theo hợp đồng tình huống. Không tạo đơn thứ hai, không ghi đè “gói riêng” và không phát hành thêm một hướng dẫn trùng hoặc mâu thuẫn.

Khách dùng chức năng bổ sung/sửa yêu cầu trên O-701. Vì kho đã nhận soạn, yêu cầu cần được kiểm tra khả năng thay đổi. Lưu bản mới và nguồn yêu cầu, kiểm tra phiên bản mà nhân viên đang thao tác để không ghi đè quyết định mới hơn.

Trước khi thông báo đã đổi, cần có quyết định chấp nhận đúng quyền, hướng dẫn hiện hành thay thế bản 1 và xác nhận phù hợp từ công việc kho rằng thay đổi đã được thực hiện hoặc cam kết theo định nghĩa trạng thái của cửa hàng. Nếu chỉ mới lưu yêu cầu, thông báo phải là đang chờ xác nhận, không phải hoàn tất. Giữ được lịch sử phiên bản 1 và ai đã nhận/thực hiện bản nào.

</details>

### Bài 4. Thiết kế đầu ra an toàn cho đơn tách giao và khoản hoàn đang chờ

Đơn độc lập O-904 gồm hai bát giống nhau, giá trước giảm 180.000 đồng/bát; giảm hàng 36.000 đồng phân bổ đều; vận chuyển 20.000 đồng đã thu đủ cùng tiền hàng. Chính sách của bài: trả một phần thì hoàn giá trị hàng thực trả, không hoàn vận chuyển, không phí xử lý, không thu hồi ưu đãi. P1 chứa một bát đã giao; P2 chứa bát còn lại và kho đang đóng gói. Lời khách ban đầu là “hai bát là quà, gói riêng”; hướng dẫn kho phiên bản 1 đã được chấp nhận. Nhân viên có ghi chú riêng “cần đối chiếu ảnh trầy men trước khi kết luận nguyên nhân”, chỉ dành cho chăm sóc khách hàng.

Khách đã gửi RR-904-1 bằng khóa K-R904, ghi “trả bát P1, hoàn 180.000”. Bát P1 đã được nhận trả và xác nhận đủ điều kiện. Hệ thống đã tạo RF-904-1 đúng số tiền theo chính sách nhưng đang chờ kết quả hoàn. Khách gửi lại nguyên yêu cầu với K-R904 và đồng thời gửi một đề nghị mới “không gói quà bát P2 nữa”; kho chưa xác nhận có thể thay đổi cách gói P2.

Yêu cầu đầu ra:

1. Tính tổng đã thu, số tiền RF-904-1 và khoản còn giữ nếu hoàn thành công; xác định tác động của lần gửi lại.
2. Lập bảng nội dung cho trang đơn người mua, công việc kho P2 và thông điệp đối tác vận chuyển. Nêu rõ phần nào bị loại, không chỉ ghi “theo phân quyền”.
3. Viết bốn tiêu chí Given–When–Then bao phủ chống hoàn trùng khi đang chờ, kết quả hoàn, yêu cầu gói P2 và lịch sử P1/quyền xem. Không giả định đề nghị mới đã được chấp nhận.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

1. Hàng trước giảm: 2 × 180.000 = 360.000; hàng thực trả: 360.000 − 36.000 = 324.000; tổng đã thu: 324.000 + 20.000 = 344.000 đồng. Mỗi bát thực trả 162.000, nên RF-904-1 là 162.000 đồng. Nếu hoàn thành công, còn giữ 344.000 − 162.000 = 182.000, gồm bát P2 là 162.000 và vận chuyển 20.000. Lần gửi lại giữ nguyên RR-904-1 và RF-904-1, không thêm lượng trả hoặc khoản hoàn; khoản đang chờ phải giữ quyền hoàn của bát P1.
2. Bảng đầu ra có thể chốt như sau:

| Đích | Được cung cấp | Không cung cấp hoặc không được khẳng định |
|---|---|---|
| Người mua đúng đơn | Lời nhắn của mình, đề nghị bỏ gói P2 đang chờ xác nhận, khoản hoàn 162.000 đang chờ kết quả | Nhận xét đối chiếu ảnh nội bộ; câu “đã đổi cách gói P2”; câu “đã nhận tiền hoàn” khi chưa có bằng chứng |
| Kho đang làm P2 | Hướng dẫn phiên bản 1 và cảnh báo có đề nghị đổi cách gói, chờ điều phối theo quyền; phạm vi bát P2 số lượng 1 | Không tự áp dụng lời khách thay cho quyết định; không đưa việc P1 hoặc nhận xét chăm sóc khách vào phiếu cho người nhận |
| Đối tác vận chuyển | Trường giao nhận đã xác nhận và chỉ dẫn giao được phép nếu có | Không gửi nhận xét về trầy men, số tiền khách đòi hoàn, toàn bộ lịch sử hoặc đề nghị đóng gói đang chờ |

3. Bốn tiêu chí mẫu:

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-01 | RR-904-1 và RF-904-1 đang chờ kết quả, quyền hoàn bát P1 đã được giữ | Khách gửi lại nguyên yêu cầu K-R904 | Trả cùng mã; không tăng số lượng nhận trả hoặc tạo thêm khoản hoàn; không cấp lại quyền hoàn bát P1 |
| BT4-02 | RF-904-1 chờ với số tiền 162.000 | Luồng thanh toán xác nhận hoàn thành công | Ghi thành công đúng 162.000; tổng còn giữ 182.000; giữ nguyên giá/giảm ban đầu và liên kết giao dịch |
| BT4-03 | P2 đang đóng gói theo phiên bản 1, chưa kiểm tra khả năng đổi | Nhận đề nghị “không gói quà P2 nữa” | Lưu đề nghị chờ xác nhận, chưa ghi đè hướng dẫn hiện hành; chỉ thông báo đã đổi sau quyết định hợp lệ và bằng chứng thực hiện theo định nghĩa trạng thái |
| BT4-04 | P1 có lịch sử đóng gói và đã giao; nhận xét ảnh chỉ dành chăm sóc khách | Xem trang đơn, xuất CSV người mua hoặc dựng lại lịch sử P1 | Không trả trường nội bộ cho người mua; không sửa lịch sử P1 từ đề nghị mới của P2; vẫn truy được phiên bản/người thực hiện P1 |

Tách từng phạm vi giúp việc trả P1 không tự hủy hoặc đổi cách gói P2. Nếu kết quả hoàn còn không rõ, phải đối soát giao dịch cũ thay vì tạo khoản mới dựa trên lời nhắn lặp lại.

</details>

## Câu hỏi tự kiểm tra

1. Nhân viên nhập hộ một lời nhắn qua điện thoại thì nguồn nội dung và người nhập phải ghi thế nào? Vì sao hai trường không thay thế nhau?
2. Vì sao một trường có tên “customer note” chưa đủ để kết luận đó là lời do người mua viết hoặc là thông tin được gửi tới mọi bên?
3. Đã chấp nhận yêu cầu gói quà khác đã thực hiện xong ở điểm nào? Cần bằng chứng gì để phân biệt?
4. Vì sao chụp ghi chú từ giỏ sang đơn lúc đặt, thay vì đồng bộ liên tục sau đó?
5. Một nhân viên viết “đã duyệt hoàn” trong ghi chú nội bộ có đủ để chuyển trạng thái khoản hoàn thành công không? Vì sao?
6. Nếu khách thêm lời nhắn “ưu tiên tôi” sau khi người khác giữ được sản phẩm cuối, quyền giữ hàng có thay đổi không? Ai quyết định?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Nguồn là khách; người nhập thực tế là nhân viên, kèm thông tin nhập hộ/kênh/thời điểm phù hợp. Giữ cả hai để không nhầm mong muốn khách với quyết định nhân viên và vẫn truy vết được việc nhập.
2. Tên trường tùy nền tảng. Trong WooCommerce, loại ghi chú gửi khách có thể do quản trị viên tạo, còn người nhận và việc thông báo được điều khiển riêng. Cần kiểm tra nguồn, mục đích và quy tắc phát hành cụ thể, không suy diễn từ tên tiếng Anh. Tra mục Order notes trong tài liệu WooCommerce ở cuối bài.
3. Chấp nhận là quyết định sẽ đáp ứng trong phạm vi cho phép; hoàn thành là kết quả công việc đã thực hiện. Cần người có quyền phê duyệt và bằng chứng công việc gắn dòng/số lượng/kiện/phiên bản/người thực hiện, không chỉ dấu đã đọc.
4. Đơn cần lưu ý định tại thời điểm chốt. Sửa giỏ đang dùng cho lần mua tiếp theo không được sửa ngầm đơn cũ; đề nghị mới trên đơn phải theo quyền, mốc khóa và lịch sử riêng.
5. Không. Phê duyệt và thực hiện hoàn là hai bước khác nhau; thành công phải có kết quả giao dịch từ luồng thanh toán liên kết đúng đơn, khoản thu và số tiền. Ghi chú chỉ giải thích, không tạo ra bằng chứng tiền đã trả lại.
6. Không. Cơ chế cấp/giữ tồn và chính sách ưu tiên đã xác định quyết định kết quả; văn bản không tạo thêm hàng hoặc tước giữ tồn hợp lệ. Nếu không giữ được, chỉ đề xuất phương án khác theo luồng được phép, chưa được tự xuất biến thể thay thế.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản ghi phân biệt được loại, nguồn thực tế và người nhập hộ; không đổi tác giả để biến lời khách thành quyết định nội bộ.
- [ ] Chỉ ra chính xác đơn/dòng/số lượng/kiện/lần trả áp dụng, kể cả khi một dòng tách sang nhiều kiện.
- [ ] Phân biệt được đã tiếp nhận, đã chấp nhận và đã thực hiện; phản hồi cho khách không cam kết vượt trạng thái đã có bằng chứng.
- [ ] Ma trận quyền kiểm tra cả vai trò và phạm vi đơn/kho/người bán; người bán A không lấy được ghi chú của B.
- [ ] Trang đơn, phản hồi dữ liệu, thư, phiếu trong hộp, CSV và thông điệp đối tác đều dùng danh sách trường được phép riêng; không chỉ ẩn bằng giao diện.
- [ ] Đề nghị giảm thêm, đổi biến thể/địa chỉ/số lượng hoặc hoàn tiền chỉ gây thay đổi qua luồng nghiệp vụ có quyền; lưu ghi chú không tự thực hiện.
- [ ] Gửi lại cùng khóa và cùng dữ liệu không tạo thêm đơn, ghi chú, giữ tồn, thu tiền hoặc khoản hoàn; cùng khóa khác dữ liệu theo đúng hợp đồng xung đột.
- [ ] Tranh mua sản phẩm cuối và thanh toán muộn được xử lý theo cơ chế giữ tồn/thanh toán; lời nhắn không vượt kết quả cấp tồn hoặc khôi phục hàng đã bán.
- [ ] Yêu cầu sửa sau khi kho nhận việc kiểm tra phiên bản và khả năng thực hiện; lịch sử hướng dẫn đã bàn giao không bị ghi đè.
- [ ] Trả một phần dùng đúng dòng, số lượng đủ điều kiện và giá trị thực trả; kiểm soát cả quyền hoàn đã dùng lẫn phần đang chờ để không hoàn trùng.
- [ ] Nội dung dài, nhạy cảm hoặc giống lệnh được xử lý như dữ liệu; không cắt âm thầm hoặc phát tán nguyên văn sang kênh không được phép.
- [ ] Hồ sơ nghiệm thu truy được từ lời nhắn đến quyết định, hướng dẫn, phiên bản thực hiện và kết quả giao dịch; đối chiếu được tổng thu/hoàn chứ không chỉ thông báo trên màn hình.

## Kết luận

Ghi chú khách mua mô tả ý định; hướng dẫn nội bộ điều phối thực hiện; phản hồi gửi khách giải thích kết quả. Ba loại này cần khác nhau về nguồn, phạm vi, quyền xem và vòng đời. Không loại nào được dùng như đường tắt để sửa giá, quyền ưu đãi, giữ tồn, số lượng giao hay số tiền hoàn.

Khi đặc tả một trường ghi chú, hãy kiểm tra bằng một câu hỏi cụ thể: nếu đoạn chữ này thay đổi nhưng chưa có quyết định nghiệp vụ nào khác, hệ thống có vô tình thay đổi quyền lợi khách hoặc phát hành thông tin sai người không? Nếu có, cần tách dữ liệu và luồng xử lý trước khi triển khai.

## Tài liệu tham khảo

Các tài liệu dưới đây là ví dụ chính thức để đối chiếu cách phân loại và phát hành ghi chú trên từng nền tảng; không thay thế bộ quy tắc nghiệp vụ giả định của bài. Tên trường và quyền hiển thị khác nhau phải được xác minh theo nền tảng, phiên bản và tích hợp thực tế.

1. [Shopify Help Center — Adding order notes to the cart page](https://help.shopify.com/en/manual/online-store/themes/customizing-themes/common-customizations/add-order-notes): tra mục đích nhận chỉ dẫn từ khách và sự khác nhau giữa order notes, cart attributes, line item properties để chọn đúng phạm vi dữ liệu.
2. [Shopify Help Center — Timeline in your Shopify admin](https://help.shopify.com/en/manual/shopify-admin/productivity-tools/timeline): tra ghi chú/bình luận trao đổi nội bộ gắn với đơn và giới hạn hiển thị cho khách; không đồng nhất Timeline với lời nhắn khách ở giỏ.
3. [WooCommerce — Single order page and manually adding an order, mục Order notes](https://woocommerce.com/document/managing-orders/view-edit-or-add-an-order/): tra phân biệt system notes, private notes và ghi chú gửi khách do quản trị viên tạo; kiểm tra tác động gửi thư khi phát hành và việc xóa bản ghi không thu hồi thư đã gửi.
