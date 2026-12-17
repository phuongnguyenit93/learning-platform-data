# Tạo hành trình hoàn liên kết với vận đơn và kiện ban đầu

> **Trọng tâm bài học:** Tạo nhánh vận chuyển hoàn có định danh riêng nhưng luôn truy ngược được vận đơn gốc, từng kiện và căn cứ quyết định hoàn. **Nguyên tắc cốt lõi:** Chỉ thay đổi trạng thái và trách nhiệm theo phạm vi được duyệt cùng bằng chứng thực tế; mã hoàn mới không xóa lịch sử giao, không nhân đôi kiện và không đặt lại COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn gốc, kiện hàng, lần giao và hành trình hoàn khi xác định tập kiện phải hoàn.
- Lập bộ liên kết từ quyết định hoàn đến hành trình, từng kiện, chặng và bằng chứng bàn giao mà không mất lịch sử chiều đi.
- Xác định điều kiện tạo, xuất, nhận một phần và đóng hành trình dựa trên nhật ký quét cùng xác nhận của bên nhận.
- Thiết kế kết quả xử lý khi tạo trùng, quét trùng, sự kiện đến sai thứ tự hoặc thao tác ngoại tuyến có xung đột.
- Đối chiếu COD đã thu, đã nộp và chưa thu để viết tiêu chí nghiệm thu tách biệt tiền với kết quả hoàn hàng.

## Bối cảnh và phạm vi nghiệp vụ

Một lô hàng bị từ chối hoặc không thể giao vẫn đang nằm trong chuỗi trách nhiệm của đơn vị logistics. Tạo hành trình hoàn không chỉ là đổi trạng thái vận đơn thành “chuyển hoàn”. Nghiệp vụ này phải trả lời được bốn câu hỏi:

- Kiện nào của vận đơn gốc phải quay về, căn cứ vào quyết định nào?
- Kiện đang ở đâu, ai giữ và bàn giao cho ai trên chiều hoàn?
- Khi quét nhãn hoàn, có truy ngược được đơn hàng, vận đơn, kiện và các lần giao trước đó không?
- Khi người gửi nhận lại một phần hoặc có lệch COD, phần nào đã hoàn tất và phần nào còn phải xử lý?

Bài học tập trung vào **chuyển hoàn về người gửi hoặc điểm nhận hoàn được người gửi ủy quyền** sau quá trình giao không thành công. Đây không phải quy trình người mua đã nhận hàng rồi tạo yêu cầu đổi trả. Nếu doanh nghiệp dùng chung nền tảng cho hai loại nghiệp vụ, cần giữ riêng loại yêu cầu, điều kiện chấp nhận và chứng từ của chúng.

Các mã, trạng thái và số tiền trong bài là ví dụ thiết kế để phân tích nghiệp vụ, không phải quy định bắt buộc của mọi hãng vận chuyển. Phạm vi hàng hóa là hàng thông thường, không nguy hiểm; mọi quyết định hoàn và thay đổi nơi nhận hoàn đều phải nằm trong thẩm quyền đã được xác lập.

## 1. Hành trình hoàn là một nhánh mới, không phải xóa chiều giao

### 1.1. Phân biệt các đối tượng

| Đối tượng | Ý nghĩa trong nghiệp vụ | Cách tham chiếu khi tạo hoàn |
|---|---|---|
| Đơn hàng | Giao dịch thương mại giữa người bán và người mua; có thể được tách giao nhiều đợt | Giữ mã đơn để đối chiếu hàng hóa và yêu cầu của chủ hàng; không dùng thay mã kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, định danh và quét khi bàn giao | Chọn chính xác những kiện cần hoàn; không mặc định toàn bộ đơn hàng đều hoàn |
| Vận đơn gốc | Hồ sơ dịch vụ vận chuyển chiều đi, có quan hệ với một hoặc nhiều kiện theo mô hình doanh nghiệp | Là liên kết gốc của hành trình hoàn; giữ nguyên lịch sử giao và nghĩa vụ phát sinh |
| Lần giao | Một lần thực hiện công việc giao cho người nhận, với thời gian, kết quả và bằng chứng riêng | Lưu các lần giao liên quan đến quyết định hoàn; không tạo hành trình hoàn mới cho mỗi lần giao thất bại |
| Hồ sơ chuyển hoàn | Quyết định và phạm vi hoàn: nguyên nhân, người phê duyệt, tập kiện, nơi nhận hoàn | Là căn cứ cho việc lập hoặc điều chỉnh hành trình hoàn |
| Hành trình hoàn | Kế hoạch và lịch sử vận chuyển ngược của tập kiện được phép hoàn | Có mã riêng, liên kết vận đơn gốc và từng kiện; có thể gồm nhiều chặng |
| Chặng hoàn | Một đoạn vận hành: kho giao → trung tâm chia chọn, trung tâm → kho trả, kho trả → người gửi | Theo dõi quét vào/ra và trách nhiệm trên từng đoạn |
| Bảng kê bàn giao | Danh sách kiện dự kiến và kết quả giao nhận giữa hai bên | Đối chiếu từng kiện thực nhận, không dùng việc đóng bảng kê để suy ra mọi kiện đã đến |

Trong một số hệ thống, “vận đơn hoàn” là chứng từ chuyên chở được cấp cho chiều hoàn. Dù có cấp mã vận đơn hoàn hay chỉ có mã hành trình nội bộ, quan hệ với vận đơn gốc và kiện gốc vẫn phải tồn tại bằng khóa dữ liệu ổn định. Không dựa vào việc người vận hành ghi mã gốc trong ô ghi chú.

### 1.2. Giữ hai chiều có thể truy vết độc lập

Ví dụ một đơn hàng có ba kiện, trong đó một kiện đã giao và hai kiện phải hoàn:

```mermaid
flowchart LR
    D["Đơn DH-804"] --> V["Vận đơn gốc VD-804"]
    V --> K1["Kiện K-804-01"]
    V --> K2["Kiện K-804-02"]
    V --> K3["Kiện K-804-03"]
    K1 --> G["Đã giao cho người nhận"]
    K2 -->|"Thuộc phạm vi hoàn"| H["Hành trình hoàn HT-804-R1"]
    K3 -->|"Thuộc phạm vi hoàn"| H
    H --> C1["Chặng 1: Kho giao → Trung tâm hoàn"]
    C1 --> C2["Chặng 2: Trung tâm hoàn → Người gửi"]
    C2 --> N["Xác nhận từng kiện thực nhận hoàn"]
```

Mở `HT-804-R1` phải thấy `VD-804`, hai kiện thuộc phạm vi hoàn và căn cứ xử lý. Mở `VD-804` phải thấy kiện nào đã giao, kiện nào đang hoàn, kiện nào đã được người gửi nhận lại. Mở một kiện phải thấy toàn bộ lịch sử từ chiều đi sang chiều hoàn, nhưng vẫn biết mỗi sự kiện thuộc hành trình nào.

Không được thay toàn bộ lịch sử vận đơn gốc bằng trạng thái “đã hoàn”. Cách đó làm mất thông tin giao một phần, khiến báo cáo có thể phủ nhận một lần giao hợp lệ hoặc gán nhầm khoản COD đã thu cho hàng chưa giao.

## 2. Chốt phạm vi liên kết trước khi chọn tuyến hoàn

### 2.1. Những thông tin phải được xác nhận

Người phân tích cần xác định nguồn dữ liệu và chủ thể chịu trách nhiệm cho từng câu trả lời sau:

| Nội dung | Căn cứ cần có | Hậu quả nếu bỏ qua |
|---|---|---|
| Đủ điều kiện hoàn chưa? | Kết quả giao, mã lý do, chính sách dịch vụ, yêu cầu hợp lệ của chủ hàng | Hoàn quá sớm trong khi vẫn còn chỉ dẫn giao hợp lệ |
| Ai được quyết định? | Vai trò được ủy quyền, người duyệt, thời điểm và phiên bản quyết định | Nhân viên có thể tự ý hoàn hoặc đổi địa chỉ nhận hoàn |
| Hoàn kiện nào? | Danh sách mã kiện thuộc vận đơn gốc, kết quả giao của từng kiện | Hoàn cả kiện đã giao hoặc bỏ sót kiện đang nằm tại kho |
| Kiện đang ở đâu và ai giữ? | Lần bàn giao được xác nhận gần nhất, vị trí lưu kho và các ngoại lệ còn mở | Lập tuyến từ một kho không giữ hàng hoặc ghi nhận xuất hàng chưa tìm thấy |
| Trả về đâu? | Điểm nhận hoàn đã được xác thực; người nhận hoặc đơn vị được ủy quyền | Mặc định trả về địa chỉ lấy hàng cũ đã không còn phù hợp |
| Có tiếp tục thu tiền người mua không? | Phạm vi giao đã chấp nhận, thỏa thuận COD và kết quả thu thực tế | Tạo lại khoản phải thu COD trên chiều hoàn hoặc xóa nhầm tiền đã thu |
| Ai chịu phí hoàn? | Thỏa thuận dịch vụ và quyết định áp dụng cho trường hợp này | Lẫn phí hoàn với COD của người mua |

Địa chỉ lấy hàng ban đầu không tự động là địa chỉ nhận hoàn. Có doanh nghiệp gom hàng hoàn về kho kiểm hàng riêng. Thay đổi điểm nhận sau khi duyệt phải có quyền, lưu phiên bản và được truyền đến các chặng chưa thực hiện; không sửa lùi điểm đến trên chứng từ của chặng đã bàn giao.

### 2.2. Quy tắc về số lượng hành trình

Một mô hình thực dụng cho bài này là:

- Một hành trình hoàn tham chiếu đúng một vận đơn gốc và một tập kiện xác định của vận đơn đó.
- Một vận đơn gốc có thể có nhiều hành trình hoàn, chẳng hạn hai kiện được quyết định hoàn ở hai thời điểm khác nhau.
- Một kiện không được thuộc hai hành trình hoàn **đang có hiệu lực cho cùng một nghĩa vụ hoàn** tại cùng thời điểm.
- Một hành trình có thể đi nhiều chặng và nhiều bảng kê. Không tạo hành trình hoàn mới chỉ vì đổi xe hoặc trung chuyển.
- Nhiều hành trình hoàn có thể được vận chuyển chung trên một chuyến xe, nhưng việc gom chuyến không xóa các quan hệ gốc.

Nếu hệ thống cho phép gom nhiều vận đơn gốc trong một hồ sơ hoàn, phải có bảng liên kết ở cấp kiện đến vận đơn gốc. Không dùng một trường “mã vận đơn gốc” duy nhất để đại diện cả nhóm.

Quy tắc không trùng ở cấp kiện không có nghĩa là một kiện chỉ được có một bản ghi hoàn trong suốt vòng đời. Một kế hoạch chưa xuất có thể bị hủy và lập lại theo quyết định hợp lệ. Hệ thống phải phân biệt bản đã hủy với bản còn hiệu lực, giữ lịch sử và chỉ duy trì một nhánh vận hành hiện hành.

## 3. Luồng nghiệp vụ từ quyết định hoàn đến kế hoạch thực thi

### Bước 1: Tiếp nhận căn cứ hoàn

Hệ thống tiếp nhận kết quả giao không thành công hoặc yêu cầu hoàn hợp lệ. Một lần giao thất bại là dữ kiện đầu vào, không phải lúc nào cũng là lệnh hoàn. Quy tắc dịch vụ quyết định cần giao lại, chờ chỉ dẫn hay được chuyển hoàn.

Căn cứ hoàn nên tham chiếu các lần giao liên quan bằng mã định danh. Lưu lý do có cấu trúc và phần mô tả bổ sung khi cần; không gom mọi trường hợp vào một lý do tự do như “không giao được”. Bằng chứng giao không thành công là căn cứ của quyết định hoàn, không được sao chép thành bằng chứng đã trả hàng cho người gửi.

### Bước 2: Đối chiếu tập kiện và xung đột

Tải danh sách kiện của vận đơn gốc và đối chiếu từng kiện với dữ liệu vận hành hiện có:

- Kiện đã giao thành công có bằng chứng hợp lệ phải được loại khỏi nhánh chuyển hoàn này.
- Kiện đã nằm trong một hành trình hoàn còn hiệu lực phải được dẫn về hành trình đó, không cấp thêm một nhánh trùng.
- Kiện có sự kiện giao hoặc bàn giao chưa đồng bộ, đang tranh chấp vị trí hay chưa xác định người giữ phải được gắn ngoại lệ.
- Kiện chưa đủ bằng chứng có thể nằm trong bản nháp hoặc danh sách chờ xác minh, nhưng không được coi là đã sẵn sàng xuất hoàn.

Thao tác “chọn tất cả” trên vận đơn nhiều kiện chỉ là tiện ích nhập liệu. Hệ thống vẫn phải kiểm tra điều kiện riêng của từng kiện và trả kết quả chi tiết.

### Bước 3: Phê duyệt phạm vi và điểm nhận hoàn

Người có thẩm quyền xác nhận danh sách kiện, lý do, nơi nhận hoàn và điều kiện vận chuyển. Bản phê duyệt phải cho biết nó dựa trên phiên bản dữ liệu nào. Nếu sau đó phạm vi thay đổi, cần ghi nhận một lần điều chỉnh có căn cứ, thay vì sửa âm thầm danh sách đã được duyệt.

Ví dụ, việc bổ sung kiện thứ ba sau khi hai kiện đầu đã xuất kho không thể chỉ là tăng số lượng trên bảng kê cũ. Cần quyết định cho kiện bổ sung đi chặng nào, ai giữ nó, và nó thuộc hành trình hiện tại hay một hành trình mới theo quy tắc vận hành.

### Bước 4: Tạo liên kết và chống tạo trùng

Trong một lần xác nhận tạo hành trình, hệ thống cần bảo đảm đồng thời:

1. Quyết định hoàn còn hiệu lực và người thao tác có quyền.
2. Từng kiện vẫn thuộc vận đơn gốc và chưa phát sinh kết quả giao hợp lệ làm mất điều kiện hoàn.
3. Không có nhánh hoàn hiệu lực khác cho cùng kiện và cùng nghĩa vụ.
4. Mã hành trình mới được tạo cùng các dòng liên kết kiện, không tồn tại mã hành trình “rỗng quan hệ”.
5. Một yêu cầu được gửi lại do mất kết nối trả về cùng kết quả đã tạo, không sinh hành trình thứ hai.

Đây là yêu cầu bảo toàn nghiệp vụ khi hai nhân viên cùng xử lý hoặc thiết bị gửi lại, không chỉ là việc vô hiệu hóa nút bấm trên màn hình. Nếu dữ liệu đã thay đổi, thông báo cần chỉ ra kiện nào xung đột và hành trình hiện hành để người vận hành tiếp tục đúng nơi.

### Bước 5: Lập tuyến và chuẩn bị bàn giao

Điểm xuất phát thực thi phải dựa trên nơi giữ kiện đã được xác nhận, không chỉ dựa vào kho dự kiến trên kế hoạch cũ. Có thể lập tuyến dự kiến trong lúc chờ gom hàng, nhưng chỉ được xuất những kiện đã đủ điều kiện.

Nếu cần nhãn hoàn, nhãn có mã hành trình hoặc mã tra cứu chiều hoàn, đồng thời vẫn truy ngược được định danh kiện gốc. Quét nhãn cũ và nhãn mới phải quy về cùng một kiện vật lý. Không tạo hai kiện chỉ vì in hai nhãn cho cùng kiện.

Hệ thống kho cần phân biệt khu chờ quyết định, khu sẵn sàng hoàn và khu có ngoại lệ. Việc điều phối xe trên hệ thống vận tải không được tự động làm kho ghi nhận đã xuất hàng.

### Bước 6: Theo dõi từng chặng và xác nhận trả lại

Mỗi lần bàn giao ghi nhận bên giao, bên nhận, danh sách kiện, thời điểm và chứng từ. Điểm nhận hoàn xác nhận số kiện thực nhận cùng tình trạng thực tế. Thiếu kiện, rách vỏ hoặc niêm phong bất thường phải được ghi rõ trong biên bản, không che bằng trạng thái “đã nhận đủ”.

Đóng hành trình chỉ sau khi đạt điều kiện nghiệp vụ đã định nghĩa. Trả hàng xong không có nghĩa mọi khoản COD của chiều đi đã đối soát xong.

## 4. Dữ liệu tối thiểu để liên kết bền vững

### 4.1. Hồ sơ hành trình và dòng kiện

| Nhóm dữ liệu | Trường nghiệp vụ tiêu biểu | Điều cần làm rõ |
|---|---|---|
| Định danh | Mã hành trình hoàn, mã hồ sơ hoàn, mã vận đơn gốc | Khóa nội bộ ổn định; mã hiển thị có thể khác theo đối tác |
| Căn cứ | Mã quyết định, lý do hoàn, lần giao liên quan, người duyệt | Có thể tra lại đúng căn cứ khi quyết định đã được điều chỉnh |
| Điểm đầu và điểm cuối | Nơi giữ dự kiến, nơi giữ đã xác nhận, điểm nhận hoàn, phiên bản địa chỉ | Phân biệt kế hoạch với thực tế; xác định bên nhận có thẩm quyền |
| Thành viên hành trình | Mã kiện gốc, trạng thái tham gia, thời điểm thêm hoặc loại khỏi kế hoạch | Có lịch sử thay đổi phạm vi; không xóa dòng đã có bàn giao |
| Kế hoạch chặng | Mã chặng, điểm giao nhận, đơn vị thực hiện, bảng kê liên quan | Đổi xe không làm mất quan hệ kiện gốc |
| Nhãn và mã đối tác | Mã kiện gốc, mã nhãn hoàn, mã vận đơn của đối tác | Ghi rõ đơn vị phát hành; một chuỗi mã không mặc nhiên duy nhất trên mọi hãng |
| Trạng thái và ngoại lệ | Trạng thái vật lý từng kiện, kết quả tổng hợp, hồ sơ sai lệch | Không gộp “hàng đã nhận” với “tiền đã đối soát” |
| Tài chính liên quan | Tham chiếu bảng kê COD chiều đi, phí hoàn và bên chịu phí | Không tạo lại khoản COD đã thuộc vận đơn gốc |

Thông tin người nhận và địa chỉ chỉ cần hiển thị cho vai trò đang thực hiện công việc có liên quan. Nhật ký phải đủ truy vết nhưng không nên sao chép tràn lan thông tin cá nhân vào ghi chú, nhãn phụ hoặc tệp xuất không cần thiết.

### 4.2. Nhật ký sự kiện

Một sự kiện quét hoặc xác nhận bàn giao cần trả lời được:

```text
Sự kiện nào: mã sự kiện, loại sự kiện, nguồn phát sinh
Đối tượng nào: kiện gốc, hành trình hoàn, chặng, bảng kê liên quan
Ai và ở đâu: người/thiết bị thao tác, điểm quét, bên giao, bên nhận
Khi nào: thời điểm xảy ra tại nguồn, thời điểm hệ thống tiếp nhận
Trình tự nào: số thứ tự tại nguồn nếu có, sự kiện hoặc chứng từ tiền nhiệm
Bằng chứng nào: liên kết biên bản, xác nhận nhận hàng, ảnh khi nghiệp vụ yêu cầu
Xử lý ra sao: đã áp dụng, trùng, chờ xác minh hoặc bị từ chối; kèm lý do
```

Nhật ký không chỉ lưu trạng thái cuối cùng. Khi xảy ra tranh chấp “kiện đã hoàn hay vẫn đang giao”, cần truy được dữ kiện nào đã làm trạng thái chuyển đổi và dữ kiện nào đang bị giữ lại để xác minh.

Trường thời điểm xảy ra không đủ để tự quyết định trình tự. Đồng hồ thiết bị có thể lệch; số thứ tự của hai thiết bị khác nhau cũng không phải thứ tự toàn mạng. Phải kết hợp quan hệ bàn giao, chặng, nguồn sự kiện và bằng chứng thực tế.

## 5. Quy tắc chuyển trạng thái và trách nhiệm

### 5.1. Tách ba mặt của trạng thái

Một thiết kế dễ kiểm soát là tách:

- **Quyết định:** nháp, chờ duyệt, đã duyệt, bị thu hồi trước khi thực thi.
- **Vật lý:** chờ chuẩn bị, sẵn sàng xuất hoàn, đang vận chuyển hoàn, đã được điểm nhận hoàn tiếp nhận.
- **Ngoại lệ và đối soát:** thiếu chứng từ, thiếu kiện, sai điểm đến, lệch COD hoặc tranh chấp trách nhiệm.

Kiện bị rách vỏ vẫn có thể được người gửi thực nhận và ký biên bản. Khi đó trạng thái vật lý là đã nhận, còn ngoại lệ hư hỏng có hồ sơ riêng. Ngược lại, một dòng dữ liệu được đối soát tiền không chứng minh kiện đã về đến người gửi.

### 5.2. Ví dụ trạng thái tổng hợp của hành trình

| Trạng thái minh họa | Điều kiện vào | Không được suy diễn |
|---|---|---|
| `DRAFT` | Đã lập bản nháp, chưa có quyết định đủ hiệu lực để thực thi | Đã được xuất hàng |
| `PLANNED` | Phạm vi đã duyệt, chưa có kiện nào xuất hoàn | Tất cả kiện đã nằm ở kho xuất |
| `IN_TRANSIT` | Có kiện đã xuất theo bàn giao hợp lệ, chưa có kiện được điểm nhận hoàn tiếp nhận | Toàn bộ kiện đã cùng lên một xe |
| `PARTIALLY_RECEIVED` | Một phần tập kiện có hiệu lực đã được điểm nhận hoàn tiếp nhận, phần còn lại chưa nhận | Phần còn lại thất lạc hoặc toàn vận đơn đã hoàn xong |
| `RECEIVED_PENDING_CLOSE` | Mọi kiện trong phạm vi có hiệu lực đã được tiếp nhận, đang kiểm tra hồ sơ đóng | Mọi ngoại lệ và nghĩa vụ tài chính đã kết thúc |
| `CLOSED` | Đủ điều kiện đóng hành trình vận hành theo quy tắc đã thống nhất | Hồ sơ COD hoặc khiếu nại độc lập cũng đã đóng |
| `CANCELED` | Kế hoạch bị hủy hợp lệ trước khi có kiện xuất hoàn | Có thể xóa dấu vết hoặc hủy ngầm một bàn giao đã xảy ra |

Trạng thái tổng hợp được tính từ dữ liệu từng kiện, không phải do nhân viên tự chọn để “khớp báo cáo”. Khi đã có một kiện nhận hoàn và các kiện khác còn đi đường, ưu tiên hiển thị `PARTIALLY_RECEIVED`, đồng thời chỉ rõ số đã nhận và số đang vận chuyển.

Nếu một kiện không bao giờ đến vì mất hàng đã được xác nhận, không được gán giả “đã nhận”. Doanh nghiệp cần quy trình kết thúc ngoại lệ riêng, với kết quả “đóng có mất hàng đã xử lý” nếu được phép. Đây là kết quả khác với hoàn đủ; số lượng và báo cáo phải giữ được sự khác biệt.

### 5.3. Các chốt kiểm soát tại bàn giao

| Sự kiện yêu cầu | Điều kiện áp dụng | Bằng chứng và tác động |
|---|---|---|
| Đưa kiện vào khu sẵn sàng hoàn | Kiện đúng phạm vi đã duyệt, quét tại nơi đang giữ hoặc đã giải quyết chênh lệch vị trí | Ghi vị trí lưu kho; chưa chuyển trách nhiệm sang đơn vị vận tải |
| Xuất chặng hoàn | Kiện sẵn sàng, đúng bảng kê và chặng, không có lệnh giữ còn hiệu lực | Ghi các kiện thực giao và xác nhận bàn giao; chỉ chuyển trách nhiệm theo điểm chốt đã thỏa thuận |
| Nhập trung tâm trung chuyển | Có chứng từ chặng đến hoặc xử lý ngoại lệ được cho phép | Ghi thực nhận, so với thực xuất; kiện thiếu vẫn là chênh lệch cần xử lý |
| Đổi tuyến hoặc điểm nhận | Có quyền và quyết định điều chỉnh hợp lệ | Cập nhật phần kế hoạch chưa thực hiện, giữ lịch sử tuyến cũ |
| Người gửi nhận hoàn | Đúng người/đơn vị được ủy quyền, kiểm đếm theo kiện | Tạo bằng chứng nhận hoàn riêng; ghi thiếu, thừa, tình trạng bất thường |
| Đóng hành trình | Đủ kết quả từng kiện và hồ sơ bàn giao; ngoại lệ đã được xử lý theo điều kiện đóng | Chốt kết quả vận hành, giữ liên kết đến các hồ sơ tài chính còn mở |

Điểm chuyển trách nhiệm phải được thống nhất trong quy trình. Quét mã bởi một phía có thể chỉ chứng minh “đã quét”, chưa đủ chứng minh phía kia chấp nhận. Nếu doanh nghiệp dùng quét một phía làm mốc tạm thời, trạng thái tạm thời và thời hạn xác nhận phải thể hiện rõ; không trình bày nó như biên bản hai bên đã ký.

## 6. Những tình huống làm đứt liên kết và cách phân tích

### 6.1. Giao một phần trước khi hoàn

Chỉ cho phép giao một phần nếu dịch vụ và chủ hàng cho phép. Khi được phép, phải xác định đơn vị chấp nhận là kiện hay dòng hàng và cách phân bổ COD. Không được chia COD theo số kiện nếu thỏa thuận không quy định như vậy.

Nếu chỉ giao nguyên kiện, một kiện đã được người mua nhận không thể đồng thời nằm trong nhánh chuyển hoàn do giao thất bại. Nếu được mở kiện giao một số món rồi hoàn phần còn lại, mã kiện ban đầu không còn mô tả đầy đủ hiện trạng đóng gói. Cần hồ sơ kiểm đếm và quan hệ từ hàng/kiện cũ sang kiện đóng lại; không chỉ đổi số lượng của kiện cũ mà bỏ lịch sử.

### 6.2. Quét trùng và gửi lại yêu cầu tạo hành trình

Có hai trường hợp khác nhau:

- **Cùng một mã sự kiện được gửi lại:** phản hồi lại kết quả đã xử lý, không tăng số kiện xuất/nhận, không tạo thêm nghĩa vụ tài chính.
- **Hai mã sự kiện khác nhau nhưng cùng một thao tác thực tế:** cần đối chiếu loại sự kiện, chặng, bảng kê và ngữ cảnh để nhận diện trùng nghiệp vụ.

Không loại mọi lần quét cùng mã kiện trong một khoảng thời gian, vì kiện có thể được quét xuất và quét nhập hợp lệ ở hai điểm khác nhau. Một lần tái kiểm đếm cũng có thể là hoạt động hợp lệ, nhưng không được tính thành hai kiện thực nhận.

Với yêu cầu tạo hành trình, khóa chống gửi lại cần gắn với lần yêu cầu đã được nhận diện. Ngoài khóa đó, vẫn cần chốt chống hai yêu cầu khác nhau cùng chiếm một kiện. Hai nhân viên dùng hai máy không thể được phép tạo hai nhánh chỉ vì mỗi yêu cầu có một mã riêng.

### 6.3. Sự kiện đến sai thứ tự

Ví dụ quét nhập trung tâm đã đồng bộ nhưng quét xuất kho giao còn nằm trên thiết bị ngoại tuyến. Không tự xóa sự kiện nhập và cũng không coi mọi quét nhập là đủ căn cứ xác nhận chuỗi bàn giao hoàn chỉnh.

Hệ thống có thể ghi nhận sự kiện đến trước ở trạng thái chờ đối chiếu, phát cảnh báo và bổ sung liên kết khi chứng từ tiền nhiệm về. Sau khi có đủ căn cứ, dựng lại trạng thái hợp lệ. Một sự kiện cũ đến muộn không được kéo kiện từ “đã được người gửi nhận” về “đang vận chuyển”.

Quy tắc chấp nhận và thời gian xử lý ngoại lệ phải do nghiệp vụ xác định. Không dùng nguyên tắc “bản ghi đến sau luôn thắng”.

### 6.4. Mất kết nối tại kho hoặc trên thiết bị giao nhận

Thiết bị cần cho người thao tác biết thao tác đang được lưu chờ gửi, đã được máy chủ xác nhận hay bị từ chối sau đồng bộ. Trạng thái “đã lưu trên máy” không được trình bày như “đã tạo hành trình hoàn thành công trên toàn hệ thống”.

Danh sách công việc và quyền thực hiện được tải trước chỉ có giá trị trong phạm vi chính sách ngoại tuyến. Nếu không kiểm tra được lệnh giữ mới hoặc một quyết định đổi phạm vi, phải có quy tắc rõ thao tác nào được tiếp tục và thao tác nào phải dừng. Không cho phép tự ý hoàn để vượt qua việc thiếu xác nhận.

Khi kết nối lại, gửi lại sự kiện với cùng mã, đối chiếu phiên bản quyết định và phát hiện xung đột. Nếu nơi khác vừa cập nhật giao thành công cho cùng kiện, không tự ghi đè một trong hai kết quả. Giữ bằng chứng, tạm khóa bước mâu thuẫn và giao người có thẩm quyền xác minh thực tế.

### 6.5. Nhãn hỏng, thay bao hoặc đóng lại kiện

- Nếu chỉ thay nhãn của cùng kiện, tạo quan hệ mã nhãn mới → mã kiện gốc và lưu người thay nhãn. Nhãn cũ được xử lý theo quy trình để tránh hai kiện khác nhau dùng cùng danh tính.
- Nếu thay bao ngoài mà không thay thành phần, ghi nhận sự kiện thay bao và bằng chứng cần thiết; việc có giữ mã kiện hay cấp mã mới phải theo quy tắc định danh đã thống nhất.
- Nếu tách một kiện thành hai hoặc gộp nhiều kiện, phải có quan hệ nguồn–đích, số lượng kiểm đếm và trách nhiệm thực hiện. Không giả định một mã kiện luôn tương ứng một đơn vị vật lý sau khi đóng lại.

Các quan hệ này phục vụ kiểm soát hàng thực, không phải lý do để tự ý sửa mô tả hoặc che đi thiếu hụt. Bài học dùng trường hợp cơ sở giữ nguyên kiện; nhánh đóng lại cần thiết kế bổ sung trước khi vận hành.

### 6.6. Hủy hoặc đảo quyết định sau khi đã xuất

Trước khi xuất, có thể hủy kế hoạch theo quyền và giải phóng các kiện về quy trình phù hợp. Sau khi đã bàn giao, không dùng thao tác hủy để phủ nhận việc hàng đang nằm trên xe. Cần quyết định điều hướng hoặc dừng tại điểm kiểm soát tiếp theo, cập nhật chặng chưa thực hiện và xác nhận bên đang giữ hàng đã nhận chỉ dẫn.

Nếu sau đó phát hiện nhập sai kết quả giao, phải có sự kiện điều chỉnh tham chiếu dữ kiện bị sửa, lý do và người phê duyệt. Không xóa nhật ký cũ rồi tạo lại lịch sử như thể sai sót chưa từng xảy ra.

## 7. Sản phẩm mẫu: hai kiện hoàn, một kiện đã giao và có lệch COD

### 7.1. Dữ kiện tình huống

Đơn `DH-804` có một vận đơn `VD-804`, gồm ba kiện nguyên vẹn. Trong tình huống này, chủ hàng cho phép giao một phần theo kiện và đã phân bổ COD trước khi giao:

| Kiện | COD được phân bổ | Kết quả chiều đi tại thời điểm xét hoàn |
|---|---:|---|
| `K-804-01` | 500.000 đồng | Người mua đã nhận, có bằng chứng giao hợp lệ; nhân viên ghi nhận đã thu đủ 500.000 đồng |
| `K-804-02` | 400.000 đồng | Người mua từ chối; đã được đưa về kho giao và xác nhận thực nhận |
| `K-804-03` | 300.000 đồng | Không giao được; đã hết phương án giao theo chỉ dẫn được duyệt, kho giao xác nhận thực nhận |
| **Tổng** | **1.200.000 đồng** | Chỉ kiện thứ nhất đã giao |

Chủ hàng có quyết định `QĐ-804-R1` phê duyệt hoàn hai kiện `K-804-02`, `K-804-03` về kho nhận hoàn `KH-NH-02`. Cả hai được giữ tại kho giao `KH-G-07`. Quyết định không cho phép thu COD của người mua trên chiều hoàn. Phí hoàn được ghi nhận riêng theo thỏa thuận dịch vụ, không lấy từ COD.

Bảng kê nộp tiền của nhân viên giao hàng cho thấy mới có 480.000 đồng được xác nhận nộp cho khoản đã thu 500.000 đồng. Chưa có chứng từ giải thích phần chênh lệch.

### 7.2. Kết quả cần có ngay khi tạo hành trình

Hệ thống tạo `HT-804-R1`, tham chiếu `VD-804`, `QĐ-804-R1` và đúng hai dòng kiện hoàn. Kiện `K-804-01` không thuộc hành trình này.

```text
HT-804-R1
  Vận đơn gốc: VD-804
  Quyết định: QĐ-804-R1
  Kiện: K-804-02, K-804-03
  Nơi giữ đã xác nhận: KH-G-07
  Điểm nhận hoàn: KH-NH-02
  COD người mua cần thu trên chiều hoàn: 0 đồng
  Tham chiếu đối soát chiều đi: bảng kê của VD-804
```

Đây là COD bằng không **trên công việc hoàn**, không phải xóa lịch sử thu 500.000 đồng của chiều đi. Bảng đối soát phải phân biệt:

- 500.000 đồng đã được ghi nhận thu từ người mua cho kiện đã giao.
- 480.000 đồng đã xác nhận nộp.
- 20.000 đồng chênh lệch chưa được giải thích, cần hồ sơ xác minh riêng.
- 700.000 đồng phân bổ cho hai kiện không giao, chưa thu từ người mua; không biến thành khoản nhân viên phải nộp chỉ vì đây là phần COD còn lại trên vận đơn.

Số tiền phải chuyển cho chủ hàng còn phụ thuộc phí, bù trừ và thỏa thuận đối soát. Không thể kết luận khoản thực chuyển chỉ bằng phép trừ ở trên.

### 7.3. Diễn biến quét và kết quả mong đợi

| Diễn biến | Xử lý đúng |
|---|---|
| Nhân viên vô tình quét `K-804-01` vào bảng kê hoàn | Không thêm kiện; báo đã giao thành công và không thuộc phạm vi quyết định. Giữ dấu vết yêu cầu bị từ chối |
| Hai nhân viên đồng thời xác nhận tạo hoàn cho `K-804-02` | Chỉ một hành trình hiệu lực nhận kiện; yêu cầu còn lại thấy liên kết hiện hành hoặc xung đột cần xử lý |
| Thiết bị gửi lại cùng sự kiện xuất `K-804-02` hai lần | Một lần xuất nghiệp vụ, không tăng số kiện |
| Sự kiện nhập trung tâm của `K-804-03` đến trước sự kiện xuất kho giao | Lưu sự kiện và chờ/đối chiếu chứng từ theo quy tắc; không bịa sự kiện xuất để làm đẹp chuỗi |
| Kho nhận hoàn ký nhận `K-804-02`, chưa thấy `K-804-03` | Hành trình hiển thị nhận một phần: 1/2 kiện. Kiện thứ ba vẫn giữ trạng thái thực tế của nó |
| Sau đó kho nhận hoàn nhận `K-804-03`, vỏ ngoài rách và có biên bản | Ghi nhận đã thực nhận kiện, mở hoặc liên kết ngoại lệ tình trạng; không đổi thành “nhận nguyên vẹn” |
| Hai kiện đều có chứng từ hợp lệ và ngoại lệ tình trạng đã xử lý đủ điều kiện đóng | Có thể đóng hành trình vận hành. Hồ sơ lệch 20.000 đồng vẫn mở nếu chưa giải quyết |

Báo cáo vận đơn gốc sau cùng phải thể hiện được “1 kiện giao thành công, 2 kiện người gửi đã nhận hoàn”, cùng liên kết tới bằng chứng tương ứng. Chỉ hiển thị một nhãn “hoàn hàng” cho cả vận đơn sẽ làm mất phần giao thành công.

### 7.4. Vì sao chọn thiết kế này?

1. **Liên kết đến từng kiện thay vì chỉ nối hai mã vận đơn:** `VD-804` có kết quả hỗn hợp; tập liên kết `{K-804-02, K-804-03}` mới diễn tả đúng hàng phải quay về. Thiết kế này cho phép nghiệm thu việc loại `K-804-01` mà vẫn truy được toàn bộ đơn `DH-804`.
2. **Một nghĩa vụ hoàn hiện hành cho mỗi kiện:** chốt kiểm tra ở thời điểm xác nhận tạo bảo vệ kho khỏi hai phiếu xuất cho cùng hàng. Khóa gửi lại xử lý phản hồi mất; kiểm tra nhánh hiệu lực xử lý hai nhân viên với hai yêu cầu độc lập. Hai chốt phục vụ hai rủi ro khác nhau.
3. **Tách thực nhận, tình trạng và tiền:** biên bản rách vỏ của `K-804-03` không phủ nhận việc kho đã nhận kiện; lệch 20.000 đồng cũng không tự biến kiện thành chưa nhận. Vì thế kết quả vận hành và hồ sơ ngoại lệ có thể cùng đúng và được xử lý bởi đúng vai trò.
4. **Giữ sự kiện đến muộn để đối chiếu thay vì viết lại lịch sử:** sự kiện nhập đến trước được giữ cùng nguồn và chứng từ chặng. Sau xác minh, chỉ bổ sung quan hệ còn thiếu; không bịa quét xuất và không cho sự kiện cũ làm lùi kết quả đã được chứng minh.

Bộ đầu ra hoàn chỉnh của tình huống gồm hồ sơ liên kết ở mục 7.2, các kết quả quét và nhận hoàn ở mục 7.3, cùng bộ tiêu chí nghiệm thu ở mục 8. Ở điểm cuối, hành trình có thể đóng vận hành theo điều kiện đã thống nhất, nhưng vẫn mở được hồ sơ rách vỏ đã xử lý và hồ sơ lệch COD còn tồn tại; không có khoản COD người mua mới trên chiều hoàn.

## 8. Tiêu chí nghiệm thu theo kết quả vận hành

Các tiêu chí dưới đây kiểm tra liên kết và tác động nghiệp vụ, không chỉ việc màn hình lưu được một biểu mẫu.

### Phạm vi và căn cứ

1. **Cho trước** vận đơn có ba kiện như ví dụ, **khi** lập hoàn theo `QĐ-804-R1`, **thì** chỉ hai kiện được duyệt xuất hiện trong hành trình; từ từng dòng có thể mở kiện gốc và vận đơn gốc.
2. **Cho trước** một lần giao thất bại nhưng chưa đủ điều kiện hoàn, **khi** nhân viên yêu cầu xuất hoàn, **thì** hệ thống không cho xuất và nêu căn cứ còn thiếu. Nếu cho lưu nháp, nháp không được tính là hàng đã chuyển hoàn.
3. **Cho trước** một kiện không thuộc vận đơn gốc hoặc đã có bằng chứng giao hợp lệ, **khi** quét thêm vào hành trình, **thì** hệ thống từ chối dòng đó và không làm thay đổi số kiện của hành trình.
4. **Cho trước** điểm nhận hoàn khác địa chỉ lấy hàng, **khi** phê duyệt, **thì** hành trình và chứng từ mới dùng đúng điểm được ủy quyền; địa chỉ lịch sử chiều đi không bị ghi đè.

### Trùng lặp, đồng thời và ngoại tuyến

5. **Cho trước** một yêu cầu tạo đã thành công nhưng phản hồi bị mất, **khi** thiết bị gửi lại cùng yêu cầu, **thì** nhận lại cùng mã hành trình; không tạo thêm nhãn hoặc thêm nhánh kiện.
6. **Cho trước** hai yêu cầu độc lập cùng chọn một kiện, **khi** xác nhận gần đồng thời, **thì** không tồn tại hai nhánh hoàn hiệu lực cho cùng nghĩa vụ của kiện đó.
7. **Cho trước** một sự kiện xuất bị gửi lại, **khi** tiếp nhận lần nữa, **thì** số thực xuất và chuỗi trách nhiệm không tăng. Sự kiện xuất và nhập hợp lệ khác nhau vẫn được giữ riêng.
8. **Cho trước** thiết bị ngoại tuyến lưu một thao tác, **khi** chưa đồng bộ, **thì** người vận hành nhìn thấy trạng thái chờ xác nhận. Sau đồng bộ, xung đột với kết quả giao ở nguồn khác được đưa ra xử lý, không tự ghi đè lịch sử.
9. **Cho trước** quét xuất đến sau quét nhập, **khi** đủ chứng từ để xác minh thứ tự, **thì** trạng thái phản ánh hành trình thực tế; sự kiện cũ đến muộn không làm lùi kiện đã được xác nhận nhận hoàn.

### Bàn giao, nhận một phần và chứng từ

10. **Cho trước** bảng kê dự kiến hai kiện nhưng thực giao một kiện, **khi** chốt bàn giao, **thì** chỉ một kiện được xác nhận đã giao cho bên tiếp theo; kiện còn lại có chênh lệch và trách nhiệm chờ xử lý.
11. **Cho trước** điểm nhận hoàn mới nhận một trong hai kiện, **khi** xem hành trình, **thì** thấy nhận một phần 1/2, mở được bằng chứng của kiện đã nhận và không thể đóng như đã nhận đủ.
12. **Cho trước** kiện nhận có rách vỏ, **khi** ký biên bản có ghi tình trạng, **thì** hệ thống lưu đồng thời việc đã nhận vật lý và ngoại lệ; không buộc người vận hành chọn một trong hai sự thật.
13. **Cho trước** hành trình đã có kiện xuất, **khi** người dùng yêu cầu hủy, **thì** không xóa bàn giao; yêu cầu phải đi theo luồng điều chỉnh được phép.

### COD và đóng hồ sơ

14. **Cho trước** ví dụ COD ở trên, **khi** tạo hoàn và khi nhận hoàn, **thì** không phát sinh yêu cầu thu 700.000 đồng từ người gửi thay cho người mua, không xóa khoản đã thu 500.000 đồng và không gán 700.000 đồng chưa thu thành tiền nhân viên còn thiếu.
15. **Cho trước** lệch thu–nộp 20.000 đồng còn mở, **khi** hai kiện đã nhận hoàn, **thì** hệ thống có thể phản ánh hoàn tất vận chuyển theo chính sách nhưng vẫn chỉ rõ hồ sơ đối soát chưa xong. Không dùng trạng thái đóng hành trình làm bằng chứng hết nghĩa vụ tiền.
16. **Cho trước** đã đóng một hành trình hoàn, **khi** truy vết từ vận đơn gốc hoặc quét nhãn hoàn còn hợp lệ, **thì** vẫn thấy quan hệ kiện, các chặng, chứng từ và lịch sử điều chỉnh; không chỉ thấy một bản ghi tổng hợp mất nguồn.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn cả đơn hàng để hoàn dù có kiện đã giao | Nhầm đơn hàng với đơn vị vật lý; kho có thể chờ một kiện đang ở người mua và phủ nhận kết quả giao hợp lệ | Đối chiếu quyết định với mã kiện và bằng chứng giao. Sai: hoàn cả `VD-804` → Đúng: chỉ liên kết `K-804-02`, `K-804-03`, giữ kết quả `K-804-01` |
| 2 | In nhãn hoàn rồi tạo luôn kiện mới, bỏ mã kiện cũ | Nhầm nhãn tra cứu với danh tính hàng; tra nhãn mới mất lịch sử, quét hai nhãn có thể bị tính hai kiện | Lập ánh xạ mã nhãn hoàn đến kiện gốc. Kiểm thử quét nhãn cũ và mới đều mở một kiện, một nghĩa vụ hoàn |
| 3 | Chỉ khóa nút tạo trên màn hình hoặc chỉ dùng mã yêu cầu để chống trùng | Hai máy gửi hai yêu cầu khác mã vẫn có thể chiếm cùng kiện; kho nhận hai lệnh xuất | Gửi lại cùng yêu cầu phải trả cùng hành trình; thêm chốt không cho hai nhánh hiệu lực cùng chiếm kiện và nghĩa vụ. Trả rõ mã hành trình hiện hành cho người thao tác |
| 4 | Lấy bản ghi nhận sau cùng làm trạng thái đúng hoặc coi lưu ngoại tuyến là đã xác nhận | Nhầm thứ tự tiếp nhận với chuỗi bàn giao; quét xuất muộn có thể kéo lùi kiện đã nhận, hoặc tạo xuất hàng chưa được phép | Giữ cả thời điểm nguồn và tiếp nhận, chặng và chứng từ tiền nhiệm. Hiển thị chờ đồng bộ/chờ xác minh; chỉ áp dụng khi đủ căn cứ, không tự bù sự kiện còn thiếu |
| 5 | Đóng bảng kê dự kiến để đánh dấu mọi kiện đã nhận đủ | Không so danh sách dự kiến, thực xuất và thực nhận; che thiếu kiện và chuyển sai trách nhiệm | Ghi kết quả theo từng dòng thực nhận và bên xác nhận. Nhận 1/2 phải hiển thị nhận một phần, giữ kiện thiếu cùng ngoại lệ đến khi đủ căn cứ giải quyết |
| 6 | Chuyển toàn bộ COD chưa thu sang nhiệm vụ hoàn hoặc đóng COD theo hành trình | Gộp tiền người mua chưa trả với tiền nhân viên đã thu; gây đòi sai hoặc xóa lệch thu–nộp | Tách COD phân bổ, đã thu, đã nộp và phí hoàn. Với `VD-804`, giữ 700.000 đồng chưa thu ngoài khoản nhân viên thiếu; mở lệch 20.000 đồng độc lập với kết quả nhận hai kiện |

## Bài thực hành

Các bài dưới đây độc lập; ngoài Bài 5 dùng tình huống mẫu, dữ kiện ở mỗi bài là giả định riêng, không cộng gộp giữa các bài. Tất cả chỉ xét hàng thông thường, không tách/gộp kiện và quyết định đúng thẩm quyền.

### 1. Xác định phạm vi và bộ liên kết

Đơn `DH-901`, vận đơn `VD-901` có ba kiện. `K-901-A` đã giao với bằng chứng `POD-901-A`. `K-901-B` bị từ chối ở lần giao `LG-901-B1`; `K-901-C` không giao được ở lần `LG-901-C1`. Kho `KG-09` đã xác nhận giữ B và C. Quyết định hiệu lực `QD-901-1` duyệt hoàn đúng B, C về `KN-09`, không thu COD trên chiều hoàn. Chưa có hành trình hoàn nào của ba kiện.

**Yêu cầu:** Lập một hồ sơ hành trình dự kiến gồm vận đơn gốc, quyết định, danh sách kiện, tham chiếu lần giao, nơi giữ, điểm nhận và COD chiều hoàn. Nêu trạng thái khởi tạo sau khi xác nhận tạo và kết quả cần giữ trên vận đơn gốc; chưa có quét xuất nào.

### 2. Chống tạo trùng và quét trùng

`VD-915` có hai kiện `K-915-A`, `K-915-B` đã được duyệt hoàn, sẵn sàng tại cùng kho. Yêu cầu `RQ-915-1` đã tạo thành công `HT-915-R1` cho cả hai nhưng thiết bị mất phản hồi. Không có hành trình hiệu lực khác. Các bản tin tiếp theo đến theo thứ tự:

| Bản tin | Nội dung |
|---|---|
| M1 | Gửi lại đúng `RQ-915-1`, không đổi nội dung |
| M2 | Máy khác gửi `RQ-915-2` để tạo hành trình mới cho `K-915-A` với cùng nghĩa vụ hoàn |
| M3 | Sự kiện xuất `EX-915-A` của A trên chặng đầu, có đủ xác nhận bàn giao |
| M4 | Gửi lại đúng sự kiện `EX-915-A` |
| M5 | Sự kiện xuất `EX-915-B` của B trên cùng chặng, có đủ xác nhận bàn giao |

**Yêu cầu:** Ghi kết quả cho từng M1–M5, số hành trình hiệu lực và số kiện thực xuất cuối cùng. Giải thích vì sao chống gửi lại yêu cầu chưa đủ để xử lý M2.

### 3. Sự kiện sai thứ tự và xung đột ngoại tuyến

`HT-926-R1` chứa một kiện `K-926-A`. Kho A lưu ngoại tuyến sự kiện xuất `E-OUT` thuộc bảng kê `BK-926`, chưa gửi lên. Sự kiện nhập `E-IN` từ kho B đến máy chủ trước, có cùng mã kiện, chặng và bảng kê; bộ phận kiểm soát chưa nhận được xác nhận bàn giao hai phía. Sau đó `E-OUT` cùng chứng từ hai phía hợp lệ được đồng bộ. Tiếp theo điểm nhận hoàn xác nhận nhận kiện bằng `E-RETURN`. Một bản gửi lại của `E-OUT` đến sau `E-RETURN`.

Xét **riêng một nhánh thay thế**, trước khi có chứng từ hai phía, hệ thống nhận thêm bằng chứng giao thành công cho người mua cũng mang mã `K-926-A`; chưa xác minh được bản ghi nào sai. Nhánh này không cộng với diễn biến đã xác minh ở trên.

**Yêu cầu:** Lập kết quả xử lý bốn mốc của nhánh chính, chỉ rõ khi nào đổi người giữ hàng đã xác nhận. Với nhánh thay thế, nêu bước phải tạm dừng, bằng chứng cần đối chiếu và cách hiển thị cho kho; không tự chọn một sự kiện là đúng chỉ vì đến sau.

### 4. Đối chiếu COD để viết tiêu chí nghiệm thu

`VD-937` được phép giao một phần nguyên kiện. COD đã phân bổ: A là 600.000 đồng, B là 250.000 đồng, C là 150.000 đồng. A đã giao và nhân viên ghi nhận thu đủ 600.000 đồng; bảng kê chỉ xác nhận nộp 570.000 đồng, chưa có khoản bù trừ được duyệt. B, C chưa giao, chưa thu tiền và đã được duyệt hoàn. Quyết định hoàn không yêu cầu thu COD người mua trên chiều hoàn; phí hoàn sẽ lập ở hồ sơ riêng, chưa chốt số tiền.

**Yêu cầu:** Lập bảng phân biệt COD phân bổ toàn vận đơn, đã thu, đã nộp, chưa thu và chênh lệch cần xác minh. Viết hai tiêu chí Cho trước–Khi–Thì: một tiêu chí khi tạo hành trình, một tiêu chí khi người gửi nhận đủ B và C nhưng lệch tiền chưa xử lý. Nêu khoản nào chưa thể tính từ dữ kiện này.

### 5. Rà soát tổng hợp trước khi đóng hành trình

Dùng đúng tình huống `VD-804` ở mục 7: một kiện đã giao, hai kiện được duyệt hoàn; đã thu 500.000 đồng, xác nhận nộp 480.000 đồng. Một nhân viên đề xuất các thao tác:

1. Chọn cả ba kiện để tạo hành trình vì chúng cùng một đơn hàng.
2. Khi xuất kho, đổi vận đơn gốc thành “đã hoàn thành hoàn hàng”.
3. Dùng mã vận đơn hoàn mới làm mã kiện mới và bỏ liên kết mã kiện cũ.
4. Ghi 700.000 đồng vào khoản COD còn phải thu trên nhiệm vụ trả hàng cho người gửi.
5. Đánh dấu nhận đủ khi kho nhận hoàn ký nhận `K-804-02`, vì bảng kê có hai dòng đã được đóng.

**Yêu cầu:** Với từng đề xuất, xác định sai ở đâu và dữ liệu hoặc chứng từ phải đối chiếu. Nêu điều kiện đóng hành trình như hoàn đủ và cách xử lý nếu sự kiện xuất `K-804-03` đến sau sự kiện nhập trung tâm. Hồ sơ COD còn lệch phải được thể hiện thế nào?

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>

### Đáp án Bài 1

Hồ sơ có thể dùng mã minh họa `HT-901-R1`: gốc `VD-901`, quyết định `QD-901-1`, thành viên `{K-901-B, K-901-C}`, tham chiếu lần giao tương ứng `{LG-901-B1, LG-901-C1}`, nơi giữ `KG-09`, điểm nhận `KN-09`, COD người mua trên chiều hoàn bằng 0 đồng. Sau xác nhận tạo hợp lệ là `PLANNED`, không phải `IN_TRANSIT`, vì chưa có kiện xuất. Vận đơn gốc vẫn giữ A đã giao và bằng chứng `POD-901-A`, B/C chờ thực hiện hoàn cùng liên kết hành trình. Phải nối từng kiện với đúng lần giao của nó để không dùng kết quả thất bại của B làm căn cứ cho A.

### Đáp án Bài 2

| Bản tin | Kết quả nghiệp vụ |
|---|---|
| M1 | Trả lại `HT-915-R1`; không tạo mã hay dòng thành viên mới vì yêu cầu này đã được xử lý |
| M2 | Không tạo nhánh hiệu lực thứ hai cho A; trả xung đột kèm `HT-915-R1` để tiếp tục ở hành trình hiện hành |
| M3 | Áp dụng một lần xuất A; ghi bàn giao và bên giữ theo xác nhận hợp lệ |
| M4 | Nhận diện bản gửi lại, trả kết quả đã áp dụng; không tăng số thực xuất |
| M5 | Áp dụng một lần xuất B, độc lập với A vì đây là kiện khác |

Cuối cùng có **1 hành trình hiệu lực, 2 kiện thực xuất**. M2 có mã yêu cầu mới nên chốt chống gửi lại theo mã yêu cầu không phát hiện được; phải kiểm tra không trùng nghĩa vụ ở cấp kiện ngay lúc xác nhận tạo. Hai lần quét hợp lệ của hai kiện không phải bản trùng chỉ vì cùng chặng.

### Đáp án Bài 3

1. `E-IN` đến trước: lưu dữ kiện nhập do B báo, đánh dấu chờ đối chiếu chuỗi bàn giao và không coi trách nhiệm hai phía đã được xác nhận. Vị trí báo cáo mới và người giữ đã xác nhận gần nhất phải phân biệt trên màn hình; phát việc xác minh bảng kê `BK-926`.
2. `E-OUT` và chứng từ hai phía về: kiểm tra cùng kiện, chặng, bảng kê, các bên và quan hệ xuất–nhập; khi đủ căn cứ mới nối sự kiện và xác nhận việc chuyển người giữ từ A sang B. Không lấy giờ tiếp nhận làm thứ tự vật lý, cũng không thêm một lần xuất giả.
3. `E-RETURN` hợp lệ: ghi người/điểm nhận hoàn thực tế cùng bằng chứng; nếu đủ mọi kiện thì chuyển `RECEIVED_PENDING_CLOSE`, chưa tự đóng khi chưa kiểm tra hồ sơ.
4. `E-OUT` gửi lại muộn: trả kết quả đã có, không chuyển người giữ về xe hay kho B và không làm lùi kết quả đã nhận hoàn.

Ở nhánh thay thế, tạm dừng bước xuất/điều hướng tiếp theo và việc chốt hoàn dựa trên chuỗi đang mâu thuẫn theo quy trình ngoại lệ. Đối chiếu bằng chứng giao cho người mua, quyết định hoàn, kiểm đếm vật lý tại điểm đang báo giữ và chứng từ `BK-926`; giao người có thẩm quyền xác minh. Kho phải thấy “xung đột kết quả giao/hoàn, chờ xác minh”, không thấy “đã xác nhận hoàn” chỉ vì thao tác đã lưu trên thiết bị. Nếu cần bảo quản hoặc kiểm đếm an toàn trong lúc chờ, ghi riêng việc đó, không coi là được phép tiếp tục xuất.

### Đáp án Bài 4

| Chỉ tiêu | Kết quả và cách hiểu |
|---|---|
| COD phân bổ toàn vận đơn | 1.000.000 đồng = 600.000 + 250.000 + 150.000 |
| Đã ghi nhận thu từ người mua | 600.000 đồng của A; giữ bằng chứng thu và giao tương ứng |
| Đã xác nhận nộp | 570.000 đồng; đây không phải tổng COD được phân bổ |
| Chưa thu | 400.000 đồng của B/C; không phải khoản nhân viên đã thu nhưng chưa nộp |
| Chênh lệch thu–nộp cần xác minh | 30.000 đồng = 600.000 − 570.000; chưa tự quy kết trách nhiệm khi chưa xác minh |
| COD người mua trên chiều hoàn | 0 đồng theo quyết định; không xóa 600.000 đồng đã thu ở chiều đi |

- **Cho trước** quyết định duyệt hoàn B/C và phân bổ trên, **khi** tạo hành trình, **thì** chỉ B/C được liên kết, không tạo khoản thu 400.000 đồng trên nhiệm vụ trả hàng và không gán nó thành tiền nhân viên còn thiếu.
- **Cho trước** B/C đã được người nhận hoàn có thẩm quyền ký nhận đủ nhưng lệch 30.000 đồng chưa giải quyết, **khi** xét đóng vận hành, **thì** kiểm tra điều kiện đóng vận chuyển riêng và vẫn hiển thị hồ sơ đối soát mở, không tự đánh dấu tiền đã tất toán.

Chưa tính được khoản thực chuyển cuối cùng cho chủ hàng hoặc phí hoàn vì thiếu thỏa thuận áp dụng, số phí và các khoản bù trừ được duyệt. Tách các chỉ tiêu giúp tránh lấy “COD tổng trừ tiền nộp” rồi quy toàn bộ thành thiếu tiền.

### Đáp án Bài 5

| Đề xuất | Kết quả rà soát và căn cứ phải đối chiếu |
|---|---|
| 1 | Sai: đơn hàng không quyết định mọi kiện đều hoàn. Đối chiếu `QĐ-804-R1`, danh sách kiện gốc và bằng chứng giao `K-804-01`; chỉ chọn `K-804-02`, `K-804-03` |
| 2 | Sai: xuất kho mới chứng minh một bước bàn giao, không chứng minh người gửi nhận lại. Đối chiếu bảng kê thực xuất với bằng chứng nhận hoàn; giữ kết quả theo từng kiện trên vận đơn gốc |
| 3 | Sai: nhãn/vận đơn hoàn không thay thế danh tính kiện gốc. Kiểm tra ánh xạ nhãn mới–kiện gốc, tra cứu hai chiều và lịch sử thay nhãn để không tạo hai kiện vật lý trên dữ liệu |
| 4 | Sai: 700.000 đồng là phần chưa thu của các kiện không giao, không phải tiền phải thu người gửi. Đối chiếu phân bổ COD, khoản đã thu 500.000 đồng và bảng kê xác nhận nộp 480.000 đồng; chỉ lệch thu–nộp 20.000 đồng đang cần xác minh |
| 5 | Sai: đóng bảng kê không thay kiểm đếm thực nhận. Kiểm tra xác nhận từng kiện và người nhận có thẩm quyền; mới có `K-804-02` thì chỉ nhận một phần 1/2 |

Với xuất `K-804-03` đến muộn, giữ dữ liệu gốc, đối chiếu chứng từ và quan hệ chặng rồi áp dụng chuyển trạng thái phù hợp; không bịa quét và không để thứ tự tiếp nhận xóa trạng thái đã được chứng minh. Đóng như hoàn đủ cần kết quả nhận cả hai kiện, bằng chứng đúng điểm nhận và ngoại lệ được xử lý đủ điều kiện đóng. Hồ sơ lệch COD 20.000 đồng phải tiếp tục nhìn thấy độc lập; đóng hành trình không chứng minh đã hết nghĩa vụ tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhiều lần giao thất bại của cùng một kiện không đồng nghĩa phải tạo nhiều hành trình hoàn?
2. Mã nhãn hoàn, mã hành trình và mã kiện gốc có thể dùng thay nhau để đếm số kiện vật lý không? Vì sao?
3. Một kiện vừa được ký nhận hoàn vừa có biên bản rách vỏ thì nên biểu diễn hai kết quả này thế nào?
4. Vì sao không thể chỉ dùng thời điểm hệ thống nhận bản tin để xác định người đang giữ hàng?
5. Khi một hành trình đã xuất hàng, vì sao đổi điểm nhận được duyệt không cho phép sửa lại chứng từ của chặng đã thực hiện?
6. Hành trình đã đóng có đủ căn cứ kết luận tiền COD đã đối soát xong không? Cần kiểm tra thêm hồ sơ nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Không tạo theo số lần giao.** Lần giao là bằng chứng cho quyết định; hành trình là nhánh thực hiện nghĩa vụ hoàn của tập kiện. Nhiều lần thất bại có thể cùng làm căn cứ cho một quyết định và một hành trình, tránh phát sinh lệnh xuất trùng.
2. **Không.** Nhãn là mã tra cứu có thể in lại, hành trình tổ chức vận chuyển có thể chứa nhiều kiện, còn kiện gốc định danh đơn vị vật lý đang theo dõi. Phải ánh xạ giữa chúng rồi đếm kiện thực tế; chỉ khi tách/gộp có kiểm đếm mới tạo quan hệ nguồn–đích theo quy tắc riêng.
3. **Ghi đã thực nhận cùng ngoại lệ tình trạng riêng.** Biên bản cho biết bên nhận đã giữ hàng nhưng hàng không nguyên vẹn; ép chọn một trạng thái duy nhất sẽ làm mất một trong hai sự thật và sai phân công xử lý.
4. **Thiết bị có thể gửi muộn, trùng hoặc lệch đồng hồ.** Phải đối chiếu chặng, các bên, chứng từ và quan hệ tiền nhiệm trước khi xác nhận trách nhiệm; thời điểm tiếp nhận chỉ cho biết hệ thống biết sự kiện lúc nào.
5. **Chứng từ cũ ghi một bàn giao đã xảy ra.** Chỉ điều chỉnh phần chưa thực hiện theo phiên bản được duyệt, thông báo bên đang giữ và giữ lịch sử tuyến cũ; sửa lùi sẽ làm mất căn cứ xác định ai giữ hàng tại chặng trước.
6. **Không.** Kiểm tra riêng bảng kê thu–nộp COD, chứng từ xác nhận/bù trừ được duyệt và hồ sơ chênh lệch còn mở. Nhận hàng và nhận tiền là hai chuỗi bằng chứng khác nhau, nên trạng thái đóng vận chuyển không thay kết quả đối soát.

</details>

## Checklist nghiệm thu

- [ ] Tra từ hành trình về đúng vận đơn gốc, quyết định và từng kiện; tra ngược từ kiện thấy cả lịch sử chiều đi và chiều hoàn.
- [ ] Kiện đã giao hợp lệ hoặc ngoài phạm vi quyết định bị loại khi tạo và khi quét thêm; thông báo chỉ rõ kiện cùng căn cứ từ chối.
- [ ] Điểm xuất dựa trên người/nơi giữ đã xác nhận; điểm nhận có ủy quyền, lưu phiên bản và không mặc định là địa chỉ lấy hàng.
- [ ] Gửi lại cùng yêu cầu tạo trả cùng hành trình; hai yêu cầu độc lập không tạo hai nhánh hiệu lực cho cùng kiện và nghĩa vụ.
- [ ] Quét cùng sự kiện hai lần chỉ ghi một tác động; xuất và nhập hợp lệ ở hai chặng/điểm vẫn giữ riêng.
- [ ] Sự kiện đến sai thứ tự được giữ và đối chiếu với chứng từ; sự kiện cũ đến muộn không làm lùi kết quả nhận hoàn đã được chứng minh.
- [ ] Thiết bị phân biệt lưu chờ gửi, đã xác nhận và bị từ chối; xung đột sau đồng bộ được giữ bằng chứng và chuyển đúng vai trò xử lý.
- [ ] Bảng kê đối chiếu dự kiến, thực xuất và thực nhận từng kiện; nhận 1/2 hiển thị nhận một phần và không đóng như hoàn đủ.
- [ ] Bằng chứng nhận hoàn tách khỏi bằng chứng giao không thành công; biên bản bất thường giữ đồng thời kết quả đã nhận và ngoại lệ tình trạng.
- [ ] COD chưa thu không bị gán thành thiếu nộp, phí hoàn không trộn với COD; đóng vận hành không tự đóng hồ sơ tiền còn lệch.
- [ ] Hủy trước xuất và điều hướng sau xuất có quyền riêng; không xóa bàn giao đã xảy ra, không sửa lùi lịch sử và không lộ dữ liệu cá nhân ngoài vai trò cần dùng.

## Kết luận

Liên kết hành trình hoàn tốt bắt đầu từ **đúng kiện, đúng vận đơn gốc và đúng quyết định**, rồi được duy trì qua từng lần quét và bàn giao. Mã hoàn mới giúp tổ chức chiều vận chuyển ngược nhưng không xóa lịch sử chiều đi, không tạo một kiện vật lý thứ hai và không tự đặt lại COD.

Khi phân tích yêu cầu, hãy dùng ba phép đối chiếu: phạm vi kiện được duyệt với kiện thực đi, thực xuất với thực nhận, và tiền đã thu với tiền đã nộp. Một trạng thái tổng hợp chỉ đáng tin khi có thể đi ngược từ nó đến các dữ kiện và bằng chứng đã tạo ra kết luận đó.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu định danh, truy vết và nghiệp vụ hoàn. Bộ mã trạng thái, phân quyền và điều kiện đóng trong bài là thiết kế minh họa cần thống nhất với doanh nghiệp, không phải các mã bắt buộc do những nguồn này quy định. Với nguồn dẫn trang gốc, tra theo tên tài liệu/chủ đề nêu kèm.

1. [GS1 – EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis)
   Tra mô hình sự kiện truy vết, đối tượng, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nhật ký liên kết giữa chiều đi, chặng hoàn và xác nhận nhận lại.
2. [GS1 – GS1 General Specifications](https://www.gs1.org/)
   Tra phần SSCC và định danh đơn vị logistics để phân biệt danh tính kiện với nhãn in lại, chứng từ vận chuyển và mã hành trình khi doanh nghiệp áp dụng định danh GS1.
3. [Liên minh Bưu chính Thế giới (UPU) – Công ước và các Quy định liên quan](https://www.upu.int/)
   Tra nội dung về bưu gửi không phát được và chuyển trả người gửi (undeliverable items, return to sender), làm căn cứ so sánh chỉ dẫn xử lý và chứng từ hoàn trong phạm vi dịch vụ bưu chính thuộc UPU; không suy rộng thành điều kiện chung cho mọi hãng logistics.
