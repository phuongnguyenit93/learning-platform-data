# Làm rõ kỳ vọng nhất quán và thời điểm thay đổi có thể quan sát được

> **Chương:** Xác định nhu cầu tích hợp và phạm vi hợp đồng  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Trong một quy trình tích hợp, thay đổi đã xảy ra ở hệ thống A **không có nghĩa** hệ thống B, ứng dụng di động hoặc nhân viên hỗ trợ đã thấy thay đổi đó ngay lập tức. Sự khác biệt giữa thời điểm **tiếp nhận yêu cầu**, **hoàn thành thay đổi nghiệp vụ**, **đồng bộ dữ liệu** và **hiển thị cho người quan sát** là nguồn gây ra nhiều lỗi khó phát hiện: người dùng vừa cập nhật thông tin nhưng thấy giá trị cũ; hai ứng dụng cùng trả hai trạng thái; một thao tác bị gửi lại vì tưởng rằng chưa hoàn thành.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Bên cạnh request–response, dữ liệu, HTTP và mã lỗi, hợp đồng cần chỉ rõ **thay đổi nào được coi là đã có hiệu lực**, **ai có thể quan sát nó**, **qua kênh nào** và **sau bao lâu**. Đây là điểm xuất phát để cân bằng tính nhất quán, độ tin cậy, hiệu năng, bảo mật và khả năng tương thích với nhu cầu tích hợp.

Sau bài này, bạn có thể:

1. Phân biệt tính nhất quán (consistency), độ mới dữ liệu (freshness), thời gian lan truyền (propagation delay) và khả năng quan sát thay đổi (visibility).
2. Xác định hệ thống có thẩm quyền, những người đọc dữ liệu và điểm mà mỗi thay đổi trở nên có thể nhìn thấy.
3. Diễn giải các mức bảo đảm như đọc sau khi ghi, đọc không lùi, nhất quán mạnh theo phạm vi xác định, giới hạn độ cũ và hội tụ cuối cùng.
4. Biến các kỳ vọng mơ hồ như “cập nhật ngay” thành điều khoản API có thể đo lường và kiểm thử.
5. Thiết kế trạng thái trung gian, thông báo, truy vấn, phục hồi và quan sát vận hành phù hợp khi dữ liệu chưa đồng bộ.

## 1. Một thay đổi có nhiều thời điểm khác nhau

Xét một nền tảng bán hàng tích hợp hãng vận chuyển. Lúc 10:00, nhân viên giao hàng quét kiện với trạng thái “Đã giao”. Hệ thống hãng vận chuyển ghi nhận sự kiện, gửi webhook đến hệ thống bán hàng, dịch vụ đơn hàng cập nhật bản sao rồi giao diện của người mua mới hiển thị “Đã giao”.

Nếu người mua mở ứng dụng lúc 10:00:05 và vẫn thấy “Đang giao”, liệu API đã sai? **Chưa thể kết luận**: cần biết hợp đồng đã cam kết trạng thái mới phải xuất hiện ở đâu, vào thời điểm nào và với mức bảo đảm gì.

| Mốc | Điều xảy ra | Ai có thể biết chắc? |
| --- | --- | --- |
| **T0 – Sự kiện thực tế** | Nhân viên quét kiện; thiết bị có thể còn đang offline. | Thiết bị và người thao tác; hệ thống trung tâm chưa chắc đã nhận. |
| **T1 – Nguồn ghi nhận** | Hệ thống hãng vận chuyển xác nhận trạng thái vào nguồn dữ liệu có thẩm quyền. | Hãng vận chuyển; một truy vấn được thiết kế phù hợp có thể thấy bản ghi mới. |
| **T2 – Truyền thông tin** | Webhook hoặc thông điệp được gửi đến hệ thống bán hàng. | Hai phía có bằng chứng gửi/nhận; có thể vẫn chưa áp dụng nghiệp vụ. |
| **T3 – Bên tích hợp áp dụng** | Dịch vụ đơn hàng kiểm tra sự kiện và cập nhật bản sao trạng thái. | Dịch vụ đơn hàng và các kênh đọc trực tiếp bản sao phù hợp. |
| **T4 – Kênh hiển thị làm mới** | Cache, API đọc hoặc giao diện người mua tải được trạng thái mới. | Người dùng đang đọc qua kênh đó. |

Để diễn đạt một kỳ vọng, phải nêu **mốc bắt đầu** và **mốc kết thúc**. “Cập nhật trong 30 giây” có thể có nghĩa từ T0 đến T1, T1 đến T3, hay T1 đến T4; đó là những cam kết rất khác nhau. Nếu thiết bị quét offline hàng giờ, không thể cam kết T0 → T4 trong vài giây chỉ bằng cách tối ưu webhook.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Câu hỏi | Diễn giải |
| --- | --- | --- |
| **Consistency – tính nhất quán** | Khi nhiều lần đọc/ghi diễn ra, hệ thống được phép trả những giá trị nào? | Mô hình quy định quan hệ giữa kết quả đọc và lịch sử ghi, theo phạm vi đã cam kết. |
| **Visibility – khả năng quan sát** | Thay đổi đã hiện ra với ai và qua giao diện nào? | Có thể thấy trên API nguồn nhưng chưa thấy ở bản sao, báo cáo hoặc UI. |
| **Freshness – độ mới** | Dữ liệu được trình bày phản ánh nguồn tại thời điểm nào? | Một bản sao có thể phản ánh trạng thái nguồn trước đó; cần định nghĩa cách đo độ cũ. |
| **Propagation delay – độ trễ lan truyền** | Từ khi nguồn ghi nhận tới khi bên nhận thấy thay đổi mất bao lâu? | Bao gồm truyền, queue, xử lý, ghi bản sao, cache và tải lại UI. |
| **Durability – tính bền vững** | Sau khi báo đã ghi nhận, dữ liệu có được lưu qua sự cố theo cam kết không? | Khác với việc dữ liệu đã đọc được ở mọi kênh. |
| **Availability – tính sẵn sàng** | Kênh có thể phục vụ yêu cầu khi có lỗi/chia cắt mạng không? | Có thể phải đánh đổi với bảo đảm nhất quán hoặc hành vi đọc cũ tùy thiết kế. |

**Nhất quán không đồng nghĩa “mọi nơi luôn giống nhau tại mọi thời điểm”.** Mô hình nhất quán là lời cam kết cụ thể về hành vi quan sát được, ở phạm vi tài nguyên, người gọi, phiên làm việc hoặc hệ thống đã xác định.

## 2. Những mức bảo đảm nhất quán cần biết

Các tên gọi dưới đây mô tả những loại bảo đảm; chúng **không mặc nhiên áp dụng cho toàn bộ một sản phẩm**. Chẳng hạn API tạo đơn có thể bảo đảm kết quả ghi ngay tại nguồn, trong khi API thống kê đọc từ kho dữ liệu chậm vài phút.

| Mức/thuộc tính | Bên gọi có thể mong đợi điều gì? | Ví dụ sử dụng và giới hạn |
| --- | --- | --- |
| **Nhất quán mạnh/linearizability** trong phạm vi một đối tượng hoặc tập thao tác xác định | Mỗi thao tác xuất hiện như có hiệu lực tại một điểm giữa lúc bắt đầu và kết thúc; lần đọc bắt đầu **sau khi** ghi hoàn tất sẽ thấy ghi đó hoặc ghi mới hơn, nếu cùng phạm vi bảo đảm. | Phù hợp quyết định giữ hàng chống bán vượt tồn; có thể tốn chi phí phối hợp và ảnh hưởng khả dụng trong một số lỗi mạng. |
| **Read your writes** – đọc thấy thay đổi của chính mình | Sau khi một phiên/người gọi ghi thành công, các lần đọc tiếp theo trong phạm vi được bảo đảm sẽ thấy kết quả ghi hoặc mới hơn. | Người dùng sửa địa chỉ rồi tải lại trang; cần chỉ rõ phiên, định danh người gọi và đường đọc. |
| **Monotonic reads** – đọc không lùi | Trong một phiên theo quy tắc đã xác định, lần đọc sau không trả trạng thái cũ hơn lần đọc trước. | Chuyển giữa các bản sao không làm trang trạng thái quay ngược từ phiên bản 18 về 16. |
| **Causal consistency** – nhất quán nhân quả | Các thay đổi có quan hệ nhân quả được quan sát theo thứ tự phù hợp; các thay đổi độc lập có thể xuất hiện theo thứ tự khác nhau. | Thông báo “đã xác nhận đơn” không nên hiện ra trước thao tác tạo đơn mà nó phụ thuộc trong phạm vi đã định. |
| **Bounded staleness** – độ cũ có giới hạn | Giá trị đọc có thể cũ, nhưng trong một giới hạn đã xác định theo thời gian hoặc số phiên bản, với các điều kiện đo cụ thể. | Dashboard được phép chậm so với nguồn tối đa một khoảng được thỏa thuận. |
| **Eventual consistency** – nhất quán cuối cùng | Nếu không có cập nhật mới và quá trình truyền/hòa giải hoạt động theo giả định của hệ thống, các bản sao cuối cùng sẽ hội tụ. | Đồng bộ trạng thái giao hàng qua webhook và bản sao để tra cứu; **không tự đưa ra hạn chót thời gian**. |

Các thuộc tính không nhất thiết tạo thành một danh sách chọn đúng một mục. Một hệ thống có thể bảo đảm *read your writes* trong phiên nhưng vẫn là *eventually consistent* giữa hai khu vực; một bản sao có thể hứa giới hạn độ cũ trong điều kiện bình thường và chuyển sang lỗi rõ ràng khi không còn đáp ứng được giới hạn.

### 2.1. Ba điều không được suy diễn

**(1) Nhận HTTP 2xx không đồng nghĩa mọi nơi thấy dữ liệu mới.** `200 OK` hay `201 Created` mô tả kết quả của lời gọi theo hợp đồng; độ mới của những API đọc khác, cache và hệ thống thứ ba phải được nêu riêng. `202 Accepted` thường chỉ rằng yêu cầu đã được chấp nhận để xử lý, chưa bảo đảm tác vụ cuối cùng hoàn tất.

**(2) Một transaction tại DB không tạo ra transaction xuyên các hệ thống.** Việc cập nhật thành công trong DB hãng vận chuyển không đồng nghĩa dịch vụ bán hàng đã áp dụng webhook. Muốn kết quả liên hệ nhiều hệ thống cần mô tả quá trình truyền, xác nhận, phục hồi và trạng thái trung gian.

**(3) Eventual consistency không phải cam kết “vài giây sẽ xong”.** Nếu nghiệp vụ có hạn chót, phải thêm mục tiêu định lượng có điều kiện và cơ chế phát hiện/xử lý khi vượt hạn. Không thể suy ra số giây từ tên mô hình nhất quán.

## 3. Vẽ hành trình quan sát thay đổi từ đầu tới cuối

Giả sử một sự kiện giao hàng được ghi nhận thành công ở hãng vận chuyển. Nền tảng bán hàng sử dụng webhook, bản sao trạng thái đơn hàng và cache cho ứng dụng khách. Sơ đồ sau thể hiện một phương án giả định:

```mermaid
sequenceDiagram
    autonumber
    participant Carrier as Hãng vận chuyển
    participant Hook as Webhook của nền tảng bán hàng
    participant Queue as Hàng đợi / xử lý sự kiện
    participant Order as Dịch vụ đơn hàng
    participant View as API đọc / cache
    actor Customer as Người mua
    Carrier->>Carrier: Ghi trạng thái DELIVERED (v17)
    Carrier->>Hook: POST sự kiện shipment.delivered (v17)
    Hook-->>Carrier: 202 Accepted - đã nhận để xử lý
    Hook->>Queue: Lưu sự kiện có thể xử lý lại
    Queue->>Order: Áp dụng sự kiện (id, version, trạng thái)
    Order->>Order: Kiểm tra phiên bản và cập nhật bản sao
    Order-->>View: Phát tín hiệu làm mới cache
    Customer->>View: GET trạng thái giao hàng
    View-->>Customer: DELIVERED, bản sao v17
```

Các điểm cần ghi vào hợp đồng:

- **Nguồn sự thật (source of truth):** hãng vận chuyển sở hữu trạng thái giao thực tế; hệ thống bán hàng sở hữu bản sao dùng hiển thị và nghiệp vụ riêng của mình.
- **Phạm vi bảo đảm:** webhook trả `202` chỉ xác nhận một mức tiếp nhận đã được định nghĩa; việc cập nhật đơn hàng là kết quả riêng có thể xảy ra sau đó.
- **Thứ tự:** `v17` chỉ có ý nghĩa khi hãng vận chuyển cam kết phiên bản tăng theo cùng một vận đơn; không tự so sánh phiên bản giữa hai vận đơn khác nhau.
- **Cách đọc:** cache có thể còn `v16` khi bản sao đã lên `v17`; cần chính sách làm mới, độ mới cho phép và phương án khi cache không thể cập nhật.
- **Bằng chứng:** mã sự kiện, mã vận đơn, phiên bản nguồn và ID tương quan giúp chứng minh thay đổi đã đi tới mốc nào.

### 3.1. Một timeline có thể gây hiểu lầm

Các thời điểm dưới đây **hoàn toàn giả định** và dùng để minh họa sự khác nhau giữa các mốc:

| Thời điểm | Sự kiện | Trạng thái người mua có thể thấy |
| --- | --- | --- |
| `10:00:00` | Hãng vận chuyển ghi nhận `DELIVERED` ở nguồn. | Có thể vẫn là `IN_TRANSIT`. |
| `10:00:02` | Webhook được nhận và đưa vào hàng đợi. | Vẫn có thể là `IN_TRANSIT`. |
| `10:00:08` | Dịch vụ đơn hàng áp dụng sự kiện và ghi bản sao. | API đọc trực tiếp bản sao có thể thấy `DELIVERED`. |
| `10:00:15` | Cache của ứng dụng được làm mới. | Lời gọi API đọc mới có thể thấy `DELIVERED`. |
| `10:00:45` | Ứng dụng đang mở tự tải lại hoặc người mua làm mới. | Người mua thấy `DELIVERED`. |

Nếu yêu cầu là **“API trạng thái của đơn phải phản ánh nguồn trong vòng 30 giây kể từ khi hãng vận chuyển ghi nhận”**, ví dụ này có thể đạt ở mốc 15 giây. Nhưng nếu yêu cầu là **“người mua đang mở màn hình phải thấy trạng thái mới trong vòng 30 giây”**, ví dụ này **không đạt** vì giao diện đến giây 45 mới thay đổi. Cùng một luồng hệ thống, hai cam kết khác nhau dẫn tới kết quả nghiệm thu khác nhau.

### 3.2. Người quan sát và kênh đọc phải được nêu đích danh

“Dữ liệu đã được cập nhật” cần gắn với **người quan sát** và **đường đọc**:

| Người quan sát | Kênh đọc | Độ mới mong đợi cần làm rõ |
| --- | --- | --- |
| Hãng vận chuyển | API nguồn hoặc nghiệp vụ nội bộ | Trạng thái đã được ghi nhận có thể đọc lại ở nguồn theo mức bảo đảm nào? |
| Dịch vụ đơn hàng | Bản sao nội bộ | Bản sao được áp dụng trước/sau khi webhook trả HTTP 2xx? |
| CSKH | Dashboard quản trị | Có dùng cache hoặc read replica? Khi dữ liệu cũ có hiển thị thời điểm đồng bộ không? |
| Người mua | Web/mobile UI | Chỉ thay đổi khi tải lại, tự polling hay nhận push? Tần suất nào phù hợp? |
| Hệ thống báo cáo | Kho dữ liệu phân tích | Có chấp nhận làm mới theo lô và nhìn dữ liệu ngày hôm trước không? |

Một bên có thể cần phản hồi gần thời gian thực để hoàn tất quy trình; bên khác chỉ cần số liệu tổng hợp theo ngày. Không nên ép mọi kênh dùng cùng mức nhất quán nếu nghiệp vụ không yêu cầu.

## 4. Chuyển câu “phải cập nhật ngay” thành yêu cầu kiểm thử được

Có thể dùng khuôn mẫu sau:

> **Khi** [sự kiện nguồn đã đạt điều kiện xác nhận], **thì** [người quan sát] **qua** [kênh cụ thể] **phải** [thấy giá trị/trạng thái và phiên bản nào] **trong** [giới hạn thời gian hoặc bảo đảm quan hệ đọc–ghi], **với** [điều kiện và cách xử lý ngoại lệ].

Ví dụ:

> Khi hãng vận chuyển ghi nhận trạng thái cuối cùng của một vận đơn, API tra cứu đơn hàng của nền tảng bán hàng phải phản ánh trạng thái đó trong ngưỡng thời gian **được hai bên xác nhận**, tính từ mốc nguồn cam kết ghi nhận đến lần đọc thành công đầu tiên từ API tra cứu. Khi vượt ngưỡng, hệ thống phải ghi nhận tình trạng chậm đồng bộ và cung cấp đường đối soát cho vận hành.

Mẫu này tránh tự đưa một con số thiếu căn cứ vào hợp đồng. **Thời hạn**, **tỉ lệ đạt**, **ngoại lệ** và **điều kiện đo** phải được người sở hữu nghiệp vụ cùng nhóm vận hành xác nhận.

### 4.1. Bảy câu hỏi khi phân tích kỳ vọng

1. **Thay đổi nào?** Tạo tài nguyên, sửa thuộc tính, đổi trạng thái, thu tiền, giữ hàng hay cập nhật dữ liệu báo cáo?
2. **Hệ thống nào xác nhận trước tiên?** Ai là nguồn có thẩm quyền, và thế nào là “đã ghi nhận” tại nguồn?
3. **Ai phải quan sát?** Chính người vừa ghi, người dùng khác, hệ thống đối tác, báo cáo hay người nhận webhook?
4. **Đọc qua đâu?** API nguồn, API bản sao, read replica, cache, ứng dụng đang mở hay truy vấn báo cáo?
5. **Tính nhất quán mong muốn là gì?** Đọc thấy ghi của mình, không đọc lùi, nhất quán mạnh, độ cũ giới hạn hoặc hội tụ cuối cùng?
6. **Tại thời điểm nào?** Ngay sau response ghi, sau sự kiện hoàn tất, trong một ngưỡng được chốt, hay chỉ ở lần đồng bộ tiếp theo?
7. **Nếu chưa thấy thay đổi?** Hiển thị “đang xử lý”, cho kiểm tra lại, thông báo chậm, đối soát, phục hồi hay cho phép thao tác tiếp?

### 4.2. Mẫu phiếu yêu cầu nhất quán/quan sát

| Trường cần chốt | Nội dung ví dụ cho trạng thái giao hàng |
| --- | --- |
| Mã và nguồn yêu cầu | `CONS-01`, phục vụ ca sử dụng “theo dõi đơn đang giao”. |
| Đối tượng và khóa | Một vận đơn xác định bằng `shipmentId`, ánh xạ sang `orderId`. |
| Thay đổi nguồn | Trạng thái và phiên bản được hãng vận chuyển ghi nhận. |
| Mốc bắt đầu đo | Timestamps/sự kiện có ý nghĩa “nguồn đã ghi nhận”; cách đồng bộ đồng hồ cần được xác định. |
| Người quan sát | Dịch vụ đơn hàng, CSKH và người mua, mỗi bên có kênh riêng. |
| Điểm kết thúc đo | API đơn hàng trả phiên bản nguồn mới khi truy vấn; UI đã render trạng thái mới là một phép đo khác. |
| Bảo đảm kỳ vọng | Bản sao hội tụ cuối cùng; chính sách độ cũ và cách thông báo chậm cần được chốt. |
| Thời hạn / tỉ lệ đạt | **TBD**: nghiệp vụ và vận hành thống nhất ngưỡng, phân vị và điều kiện đo. |
| Ngoại lệ | Mất kết nối đối tác, thiết bị offline, webhook thiếu, lịch sử trạng thái được sửa. |
| Phục hồi | Retry, kiểm tra theo định danh, replay, đối soát, cảnh báo và xử lý thủ công. |
| Người chịu trách nhiệm | Chủ API nguồn, chủ tích hợp, chủ UI và đầu mối vận hành. |
| Phép thử | Gửi sự kiện, đo mốc nhận/áp dụng/đọc, kiểm tra vượt ngưỡng và tình huống lỗi. |

**TBD (to be determined)** là một câu hỏi mở có người chốt, không phải một giá trị đủ để nghiệm thu. Nếu khả năng đáp ứng không được đo lường, phải ghi rõ giả định và thiết kế phép đo trước khi cam kết SLO.

## 5. Những nhu cầu nhất quán khác nhau đòi các thiết kế khác nhau

### 5.1. Cập nhật thông tin tài khoản: thường cần đọc thấy ghi của mình

Người dùng đổi tên hiển thị và nhận `200 OK`. Khi ngay lập tức mở lại hồ sơ, thấy tên cũ có thể làm họ tưởng thao tác thất bại.

Nếu chốt yêu cầu **read your writes**, cần xác định phạm vi: cùng tài khoản, cùng phiên hay mọi thiết bị? Có thể đáp ứng bằng đọc từ nguồn có thẩm quyền, phiên bản đọc tối thiểu, session token hoặc cập nhật giao diện một cách có kiểm soát. Chỉ cập nhật UI “lạc quan” (*optimistic UI*) mà không kiểm tra kết quả ở server **không chứng minh dữ liệu đã được ghi**.

### 5.2. Giữ tồn kho: cần bảo vệ bất biến tại nguồn

Giả sử kho còn một sản phẩm và hai checkout đồng thời muốn giữ một đơn vị. Đọc số lượng tồn qua API có cache rồi mỗi consumer tự quyết định giữ hàng có thể dẫn đến bán vượt tồn. Yêu cầu phù hợp hơn là provider có thẩm quyền thực hiện **kiểm tra và giữ hàng như một thao tác bảo vệ bất biến**, sao cho không có hai lần giữ thành công cùng tiêu thụ một đơn vị cuối.

Kết quả có thể được phản hồi đồng bộ hoặc qua quy trình bất đồng bộ, nhưng hợp đồng phải phân biệt **đã tiếp nhận**, **đã giữ thành công**, **không đủ hàng** và **chưa biết kết quả do lỗi mạng**. Đây là yêu cầu bảo đảm nghiệp vụ ở nguồn, khác với mức độ mới của dashboard hiển thị tồn kho.

### 5.3. Theo dõi vận chuyển: có thể chấp nhận hội tụ có kiểm soát

Trạng thái giao hàng có thể đi qua webhook, queue, bản sao và cache. Nhiều hành trình chấp nhận độ trễ cập nhật có giới hạn vận hành nhưng không chấp nhận UI tự báo đã giao khi nguồn chưa xác nhận. Cần tách **độ mới cho phép** khỏi **tính đúng đắn**: chậm vài giây và hiển thị rõ “cập nhật lần cuối lúc…” có thể phù hợp; tự suy diễn trạng thái cuối không có bằng chứng là không phù hợp.

### 5.4. Dashboard doanh thu: ưu tiên ảnh chụp nhất quán theo kỳ

Một báo cáo doanh thu chốt theo ngày có thể không cần từng giao dịch xuất hiện ngay. Nhưng báo cáo phải rõ kỳ dữ liệu, thời điểm cắt và cách xử lý điều chỉnh đến muộn. **Snapshot nhất quán tại một mốc được công bố** có thể hữu ích hơn một số liệu thay đổi liên tục mà các thành phần tổng hợp không cùng thời điểm.

| Ca sử dụng | Điều quan trọng nhất | Hướng bảo đảm thường cần xem xét |
| --- | --- | --- |
| Sửa hồ sơ rồi đọc lại | Người dùng tin rằng thay đổi được lưu | Read your writes theo phạm vi đã chốt. |
| Giữ hàng cuối cùng | Không vi phạm quy tắc số lượng | Thao tác quyết định có bảo đảm nhất quán phù hợp tại nguồn. |
| Theo dõi giao hàng | Tiến độ đủ mới và không sai nguồn | Hội tụ cuối cùng, độ mới có chỉ tiêu, cách kiểm tra lại. |
| Báo cáo định kỳ | Số liệu cùng thời điểm chốt, có thể đối chiếu | Snapshot/kỳ dữ liệu, quy tắc điều chỉnh và hạn làm mới. |

## 6. Xác nhận HTTP, kết quả nghiệp vụ và khả năng đọc phải tách bạch

Một trong những nguyên nhân phổ biến gây lỗi tích hợp là sử dụng từ **“thành công”** cho ba điều khác nhau:

1. **Tiếp nhận thành công:** server nhận và chấp nhận xử lý một yêu cầu, ví dụ trả `202 Accepted`.
2. **Xử lý nghiệp vụ hoàn tất:** trạng thái của đối tượng đã chuyển thành công hoặc thất bại theo quy tắc, không chỉ là “đã đưa vào queue”.
3. **Kết quả đã quan sát được:** một API đọc, webhook hoặc giao diện cụ thể hiện có thể thấy kết quả cuối; thời gian có thể chậm hơn mốc (2).

Ví dụ một API tạo vận đơn bất đồng bộ:

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-248-shipment-1

{
  "requestId": "order-248-shipment-1",
  "orderId": "order-248",
  "packageWeightGrams": 650
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/order-248-shipment-1

{
  "requestId": "order-248-shipment-1",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/order-248-shipment-1"
}
```

Sau khi xử lý, một lần truy vấn có thể cho biết kết quả cuối:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "requestId": "order-248-shipment-1",
  "processingStatus": "SUCCEEDED",
  "shipmentId": "ship-248",
  "completedAt": "2026-11-27T03:00:12Z"
}
```

Các đường dẫn và giá trị trên là **minh họa**, không phải API chuẩn. Với `202 Accepted`, consumer cần biết **nơi tra cứu**, **điều kiện kết thúc**, **khoảng thời gian nên kiểm tra**, **cách nhận lỗi cuối** và **cách xử lý khi response mất**. `SUCCEEDED` phải được định nghĩa rõ tương ứng với “đã tạo vận đơn”, chứ không chỉ “đã gửi yêu cầu sang hệ thống khác”.

### 6.1. Cần có phiên bản hoặc mốc dữ liệu khi đọc bản sao

Một API đơn hàng có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "order-248",
  "shipmentId": "ship-248",
  "deliveryStatus": "IN_TRANSIT",
  "sourceVersion": 16,
  "sourceUpdatedAt": "2026-11-27T02:58:00Z",
  "lastSynchronizedAt": "2026-11-27T02:58:03Z"
}
```

Những trường này giúp người đọc biết **bản sao đã áp dụng phiên bản nào và khi nào đồng bộ lần cuối**. Nhưng `lastSynchronizedAt` **không chứng minh** bản sao mới nhất nếu nguồn có sự kiện chưa gửi; `sourceUpdatedAt` chỉ đáng tin trong phạm vi đồng hồ và quy tắc timestamp nguồn. Nếu cần đưa ra cam kết “không cũ quá N giây”, phải có cách đo hoặc xác thực thích hợp, chứ không chỉ trừ thời gian hiện tại với timestamp của sự kiện cuối cùng đã nhận.

Có thể cân nhắc `ETag`/điều kiện đọc và ghi để kiểm soát phiên bản biểu diễn của một tài nguyên HTTP. Tuy nhiên, `ETag` phục vụ validator của biểu diễn theo hợp đồng HTTP, **không mặc nhiên bằng** phiên bản nghiệp vụ của vận đơn hay thứ tự sự kiện trên hệ thống khác. Không dùng lẫn hai định danh nếu chưa định nghĩa ánh xạ.

## 7. Sự kiện đến muộn, đến trùng và sai thứ tự ảnh hưởng tính nhất quán

Trong tích hợp bất đồng bộ, cơ chế truyền tin thường có nguy cơ giao lại thông điệp, trì hoãn hoặc đưa các sự kiện của những đối tượng khác nhau đến theo thứ tự không định trước. Vì vậy, kỳ vọng nhất quán phải có quy tắc xử lý cụ thể cho các tình huống này.

### 7.1. Ví dụ: trạng thái bị quay lùi

Hãng vận chuyển phát hai sự kiện của cùng vận đơn:

```json
{
  "eventId": "evt-817",
  "shipmentId": "ship-248",
  "sourceVersion": 17,
  "status": "DELIVERED",
  "occurredAt": "2026-11-27T03:01:00Z"
}
```

```json
{
  "eventId": "evt-816",
  "shipmentId": "ship-248",
  "sourceVersion": 16,
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-27T03:00:00Z"
}
```

Giả sử sự kiện `v17` đến trước và đã được áp dụng. Khi `v16` đến sau, consumer không nên **ghi đè** trạng thái mới thành `IN_TRANSIT`. Một chiến lược khả thi là kiểm tra `(shipmentId, sourceVersion)` và chỉ áp dụng nếu phiên bản mới hợp lệ theo hợp đồng nguồn. Hợp đồng cũng cần định nghĩa xử lý khi **thiếu phiên bản trung gian**, nếu có sự kiện sửa lịch sử hoặc nếu provider cho phép chuyển trạng thái như `DELIVERED → RETURNING`. Không thể chỉ so sánh thứ hạng tên trạng thái để quyết định đâu là mới hơn.

### 7.2. Bảng tình huống và yêu cầu tương ứng

| Tình huống | Dấu hiệu | Yêu cầu có thể đặt ra |
| --- | --- | --- |
| **Trùng sự kiện** | Cùng `eventId` được gửi nhiều lần. | Consumer nhận biết lặp và không thực hiện tác động nghiệp vụ hai lần. |
| **Sai thứ tự** | Phiên bản thấp đến sau phiên bản cao. | Có quy tắc phiên bản/thứ tự theo từng đối tượng, không cho dữ liệu cũ ghi đè vô điều kiện. |
| **Mất sự kiện** | Đơn giữ `v14` trong khi nguồn đã lên `v17`. | Có đường tra cứu, replay hoặc đối soát; phát hiện chậm và có trách nhiệm xử lý. |
| **Cập nhật đồng thời** | Nhiều bên sửa cùng trường gần cùng lúc. | Quy định nguồn có thẩm quyền, kiểm soát xung đột, phiên bản kỳ vọng hoặc quy tắc hòa giải. |
| **Consumer tạm dừng** | Queue backlog tăng, bản sao chậm. | Ngưỡng cảnh báo, giới hạn tải, xử lý bù và hiển thị trạng thái độ mới. |
| **Đồng hồ lệch** | `occurredAt` của sự kiện mới nhỏ hơn sự kiện cũ. | Không tự dùng timestamp giữa các máy làm thứ tự tuyệt đối; cần version/sequence hoặc quy tắc nguồn. |
| **Sửa trạng thái đã công bố** | Có correction, hoàn hàng, hoàn tiền. | Mô hình vòng đời, lý do sửa và lịch sử/audit rõ ràng; không giả định trạng thái cuối là bất biến nếu nghiệp vụ cho phép thay đổi. |

Tính **idempotent** ở consumer nghĩa là áp dụng lại cùng một thông điệp không tạo thêm tác động không mong muốn. Nó **không tự bảo đảm tính mới**: consumer có thể xử lý trùng đúng cách nhưng vẫn bị thiếu sự kiện mới nhất. Vì vậy cần kết hợp deduplication, kiểm soát thứ tự và đối soát.

### 7.3. Phân biệt thời điểm xảy ra và thời điểm quan sát

Trong một sự kiện tích hợp, nên phân biệt:

- `occurredAt`: thời điểm nghiệp vụ được nguồn ghi nhận là đã xảy ra, theo quy ước của nguồn.
- `publishedAt`: thời điểm nguồn phát sự kiện, nếu có.
- `receivedAt`: thời điểm hệ thống nhận ghi nhận sự kiện.
- `appliedAt`: thời điểm consumer cập nhật trạng thái nghiệp vụ của nó.
- `displayedAt`: thời điểm một giao diện thực sự hiển thị; có thể cần telemetry phía client để đo.

Các timestamp từ **nhiều máy** chịu ảnh hưởng sai lệch đồng hồ, trễ mạng, thiết bị offline và chất lượng đo. Khi đo độ trễ xuyên hệ thống, cần làm rõ đồng bộ thời gian, sai số chấp nhận được và điểm thu thập. **Thứ tự thay đổi theo một đối tượng nên dựa vào ngữ nghĩa/phiên bản nguồn khi có**, không chỉ dựa vào timestamp máy nhận.

## 8. Các chiến lược đáp ứng yêu cầu quan sát

Không có một cơ chế đồng bộ nào phù hợp mọi hành trình. Đưa ra lựa chọn sau khi xác định **ai cần thấy dữ liệu gì và khi nào**, thay vì bắt đầu bằng tên công nghệ.

| Chiến lược | Phù hợp khi | Đánh đổi cần cân nhắc |
| --- | --- | --- |
| **Đọc trực tiếp từ nguồn có thẩm quyền** | Cần dữ liệu hiện hành hoặc kết quả quyết định nghiệp vụ. | Tăng phụ thuộc vào khả dụng, độ trễ, giới hạn tải và quyền truy cập của nguồn. |
| **Read-your-writes routing/session token** | Chính consumer vừa ghi cần đọc lại kết quả mới trong phiên. | Cần định nghĩa phiên bản/phiên, điều kiện chuyển tuyến và xử lý khi nơi đọc chưa bắt kịp. |
| **Polling API** | Consumer cần kết quả cuối sau `202`, chưa có kênh push thích hợp. | Tăng số lượt gọi và độ trễ phụ thuộc chu kỳ kiểm tra; cần backoff và timeout nghiệp vụ. |
| **Webhook/event** | Nhiều consumer cần biết thay đổi khi nguồn phát sự kiện. | Gửi trùng, mất, trễ, bảo mật webhook và xử lý thứ tự/khôi phục. |
| **Read model / projection** | Cần đọc nhanh, tổng hợp nhiều nguồn và chịu tải lớn. | Có độ trễ cập nhật; cần mốc dữ liệu, giám sát lag và nguồn đối soát. |
| **Cache với chính sách làm mới** | Đọc nhiều, dữ liệu có thể cũ trong giới hạn chấp nhận được. | TTL không tự bảo đảm độ mới nguồn; invalidation có thể thất bại. |
| **Truy vấn theo lô / snapshot báo cáo** | Nghiệp vụ cần số liệu theo kỳ thay vì gần thời gian thực. | Cần công bố kỳ chốt, thời điểm cập nhật và cách điều chỉnh bản ghi đến muộn. |

### 8.1. Tình huống mất kết nối: nên hiển thị gì?

Giả sử hệ thống bán hàng mất kết nối hãng vận chuyển. Có ba lựa chọn khác nhau về trải nghiệm, tất cả đều cần được xác nhận:

1. **Hiển thị trạng thái cuối đã biết** kèm mốc “cập nhật lúc …” và thông báo dữ liệu có thể chưa mới.
2. **Hiển thị đang cập nhật/không xác định** nếu dữ liệu cũ có thể khiến người dùng quyết định sai.
3. **Tạm từ chối một thao tác nhạy cảm** nếu bắt buộc phải kiểm tra trạng thái hiện hành từ nguồn trước khi tiếp tục.

Ví dụ: chỉ hiển thị tiến độ giao hàng có thể chấp nhận dữ liệu cũ; tự động hoàn tiền hoặc hủy giao hàng dựa vào một bản sao quá hạn có thể gây hậu quả nghiệp vụ lớn. **Mức nhất quán cần xuất phát từ rủi ro của quyết định được đưa ra**, không chỉ từ mong muốn tăng tốc độ API.

### 8.2. Đồng bộ qua sự kiện phải có khả năng khôi phục

Trong thiết kế dùng sự kiện, các thành phần thường cần:

- Một cách ghi nhận thay đổi và tạo sự kiện tin cậy ở nguồn; có thể đánh giá outbox hoặc cơ chế phát sự kiện phù hợp để giảm nguy cơ “ghi DB thành công nhưng không phát được sự kiện”.
- Một cơ chế nhận có thể xử lý an toàn sự kiện trùng và có mã sự kiện/đối tượng để truy vết.
- Quy tắc thứ tự, phiên bản và trạng thái chuyển tiếp hợp lệ, theo phạm vi nghiệp vụ.
- Đường tra cứu trạng thái nguồn, phát lại hoặc đối soát khi consumer bị mất sự kiện.
- Cảnh báo backlog, lag, sự kiện lỗi không thể áp dụng và ngưỡng yêu cầu bị vượt.

Outbox, queue hoặc event broker là **phương án kỹ thuật**, không phải mục tiêu nghiệp vụ. Điều được chốt trong hợp đồng là kết quả quan sát, độ tin cậy và cách phục hồi; công nghệ triển khai phải chứng minh đáp ứng các cam kết đó.

## 9. Đặt chỉ tiêu đo lường và tiêu chí chấp nhận

Mục tiêu “dữ liệu phải mới” không thể kiểm thử. Một định nghĩa có thể dùng là **độ trễ quan sát** của một cập nhật:

\[
L_{visibility}=T_{first\ visible\ read}-T_{source\ committed}
\]

Trong đó `T_source committed` là mốc nguồn đã xác nhận cập nhật theo định nghĩa đã chốt; `T_first visible read` là thời điểm lần đọc đầu tiên trên **kênh được đo** trả trạng thái/phiên bản cần có. Công thức này cần cách thu thập hai mốc và chính sách xử lý sai lệch đồng hồ. Nếu chỉ theo dõi `receivedAt` và `appliedAt` ở **cùng một tiến trình/đồng hồ đo đơn điệu**, có thể đo chính xác hơn độ trễ xử lý nội bộ nhưng **không thay thế** phép đo từ nguồn tới người dùng.

### 9.1. Phải chốt đơn vị đo và phân vị

| Thuộc tính | Câu hỏi cần quyết định |
| --- | --- |
| Điểm bắt đầu | Sự kiện thực tế, nguồn ghi nhận, hay consumer nhận? |
| Điểm kết thúc | API đọc bản sao, UI đang mở hay lần tải lại tiếp theo? |
| Tập đối tượng | Toàn bộ giao dịch hay chỉ một khu vực, loại khách hàng, loại sự kiện? |
| Thước đo | Thời gian tối đa, phần trăm hoàn thành trong ngưỡng, `p95`/`p99`, độ cũ tại lúc đọc? |
| Điều kiện | Phụ thuộc provider hoạt động, thiết bị online, quyền truy cập, dữ liệu hợp lệ? |
| Ngoại lệ và vi phạm | Khi vượt ngưỡng, bên nào phát hiện, cảnh báo và xử lý? |
| Cửa sổ đánh giá | Theo ngày/tuần/tháng, thời gian hoạt động và giờ cao điểm? |

Ví dụ **chỉ để minh họa cấu trúc**, không phải một SLO khuyến nghị: “Trong các sự kiện trạng thái đã được nguồn cam kết và gửi theo hợp đồng khi kết nối bình thường, **99%** phải được API đơn hàng quan sát ở phiên bản mới trong **60 giây** tính từ mốc nguồn ghi nhận; đo trên cửa sổ **7 ngày**. Các sự kiện vượt ngưỡng được ghi nhận và đối soát.” Trong triển khai thật, phải xác nhận con số 99%, 60 giây, 7 ngày bằng nhu cầu, dữ liệu nền, khả năng đối tác và chi phí vận hành; không dùng những con số ví dụ này làm cam kết mặc định.

`p95` của độ trễ **không có nghĩa mọi yêu cầu đều đạt** ngưỡng; một tỉ lệ nhỏ vẫn có thể chậm rất lâu. Do đó, với quy trình có hậu quả lớn, cần thêm quy tắc phát hiện các trường hợp bị kẹt, giới hạn chờ nghiệp vụ và đường khôi phục, thay vì chỉ báo một phân vị đẹp.

### 9.2. Tiêu chí chấp nhận Given–When–Then

**AC-01 — Đọc thấy bản ghi vừa sửa trong phạm vi được bảo đảm**

```gherkin
Given người dùng được phép sửa địa chỉ và hệ thống trả xác nhận ghi thành công
When chính người dùng đó tra cứu lại hồ sơ qua kênh thuộc phạm vi read-your-writes
Then API trả địa chỉ vừa ghi hoặc phiên bản hợp lệ mới hơn
And không trả bản cũ chỉ vì chuyển sang một read replica chậm
```

**AC-02 — Quan sát cập nhật vận chuyển đúng mốc**

```gherkin
Given nguồn đã cam kết trạng thái DELIVERED của vận đơn ship-248 tại phiên bản 17
And yêu cầu đã chốt ngưỡng lan truyền, tập quan sát và cách đo
When sự kiện được chuyển qua hệ thống tích hợp theo điều kiện vận hành đã thống nhất
Then API đọc đơn hàng trả trạng thái đúng theo phiên bản nguồn
And phép đo ghi nhận có đạt ngưỡng đã chốt hay không
And nếu vượt ngưỡng thì sự kiện chậm được cảnh báo và đưa vào đối soát
```

**AC-03 — Nhận sự kiện cũ sau sự kiện mới**

```gherkin
Given bản sao vận đơn ship-248 đã áp dụng phiên bản nguồn 17
When sự kiện hợp lệ nhưng cũ hơn với phiên bản 16 đến sau
Then bản sao không bị ghi đè về phiên bản 16
And hệ thống ghi nhận việc bỏ qua hoặc xử lý theo quy tắc đã chốt
```

**AC-04 — Không báo hoàn tất khi chỉ mới tiếp nhận**

```gherkin
Given yêu cầu tạo vận đơn được xử lý bất đồng bộ
When API trả 202 Accepted với trạng thái PENDING
Then consumer hiển thị trạng thái đang xử lý
And chỉ hiển thị vận đơn đã tạo khi nhận hoặc tra cứu được kết quả SUCCEEDED
And có cách xử lý kết quả FAILED hoặc quá hạn chờ
```

**AC-05 — Mất webhook và khôi phục trạng thái**

```gherkin
Given nguồn đã chuyển vận đơn sang phiên bản 18
And hệ thống nhận bị mất sự kiện phiên bản 18
When cơ chế đối soát phát hiện bản sao vẫn ở phiên bản 17
Then hệ thống thực hiện quy trình phục hồi đã thống nhất
And bản sao cuối cùng phản ánh phiên bản nguồn hợp lệ
And có bằng chứng về thời điểm phát hiện và áp dụng thành công
```

### 9.3. Kiểm thử thời gian và thứ tự cần công cụ quan sát phù hợp

Một bài kiểm thử có thể tạo sự kiện ở nguồn, ghi ID/version, liên tục truy vấn kênh đọc mục tiêu, rồi tính độ trễ tới lần thấy phiên bản mới. Với giao diện đang mở, cần kiểm thử cơ chế polling/push và thời điểm UI render, không chỉ API trả dữ liệu.

Thử cả tải cao, phân vùng mạng, hàng đợi tồn đọng, cache cũ, sự kiện trùng/sai thứ tự, consumer khởi động lại và nguồn gửi correction. Khi đánh giá số liệu, phân biệt **không đo được** với **đã đạt**: sự kiện thiếu mốc đối chiếu không thể âm thầm loại khỏi mẫu để làm kết quả đẹp hơn.

## 10. Giám sát để chứng minh hợp đồng được duy trì

Không thể xác nhận tính nhất quán qua một bài thử thành công rồi coi là hoàn tất. Một hệ thống tích hợp cần quan sát liên tục những gì đã được hợp đồng hứa:

| Tín hiệu | Ý nghĩa | Lưu ý khi sử dụng |
| --- | --- | --- |
| `sourceVersion` và `appliedVersion` theo đối tượng | Biết bản sao đang ở phiên bản nào của nguồn. | Chỉ so sánh khi provider có quy tắc version ổn định trong cùng phạm vi. |
| Độ trễ từ nhận đến áp dụng | Phát hiện consumer xử lý chậm, queue tắc. | Chỉ đo phần sau khi nhận; không chứng minh trễ toàn chuỗi. |
| Backlog và tuổi thông điệp cũ nhất | Phát hiện cập nhật chưa xử lý. | Cần theo dõi retry và sự kiện không thể xử lý. |
| Số sự kiện bỏ qua do trùng/cũ | Biết tỷ lệ gửi lại và sai thứ tự. | Tăng đột biến cần điều tra, không mặc định là lỗi nghiệp vụ. |
| Tỷ lệ đối soát có sai khác | Phát hiện chênh giữa nguồn và bản sao. | Phải có đường tra cứu nguồn có thẩm quyền. |
| Độ trễ hiển thị trên UI | Đo thời gian người dùng thực sự thấy thay đổi. | Cần telemetry và đồng bộ mốc đo phù hợp; chú ý quyền riêng tư. |
| Tỷ lệ vượt SLO và thời gian phục hồi | Đánh giá cam kết và năng lực xử lý vi phạm. | Dùng đúng tập mẫu, mốc và điều kiện đã thỏa thuận. |

Với thông tin cá nhân, tránh ghi nội dung nhạy cảm vào log chỉ để đo đồng bộ. Thường có thể dùng **mã tương quan, mã đối tượng được bảo vệ phù hợp, phiên bản và timestamp**; phân quyền rõ cho đội vận hành khi truy cập dữ liệu điều tra.

### 10.1. Xác định trách nhiệm khi có sai khác

Nếu hãng vận chuyển đã ghi sự kiện nhưng chưa phát webhook, ai phát hiện và phát lại? Nếu webhook đã tới nhưng dịch vụ đơn hàng chưa áp dụng, ai xử lý backlog? Nếu API đơn hàng có dữ liệu mới nhưng UI còn cache cũ, đội nào chịu trách nhiệm làm mới? Bảng phân công phải đi qua **từng mốc của hành trình quan sát**, không chỉ ghi một dòng “đội API chịu trách nhiệm”.

Mỗi bên cần thống nhất dữ liệu có thể dùng để điều tra, giới hạn thời gian lưu, đầu mối hỗ trợ, mức độ ưu tiên sự cố và kênh trao đổi khi yêu cầu về độ mới không được đáp ứng.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách làm rõ |
| --- | --- | --- |
| “API trả 200 là mọi nơi đã cập nhật.” | Người dùng thấy dữ liệu cũ và gửi lại thao tác. | Phân biệt kết quả ghi, bản sao và kênh quan sát. |
| “Webhook trả 2xx nghĩa là consumer đã xử lý xong.” | Provider tưởng dữ liệu đã áp dụng. | Quy định 2xx xác nhận điều gì; có thể chỉ là nhận vào hàng đợi. |
| “Eventual consistency nghĩa là dưới vài giây.” | Cam kết mơ hồ, không thể nghiệm thu. | Chốt SLO độ trễ riêng và các giả định khi đo. |
| “Có timestamp là biết sự kiện nào mới nhất.” | Đồng hồ lệch hoặc dữ liệu đến muộn làm trạng thái lùi. | Dùng phiên bản/sequence và quy tắc nguồn trong phạm vi phù hợp. |
| “Retry giúp dữ liệu nhất quán.” | Thao tác lặp gây tác dụng phụ trùng. | Thiết kế idempotency, tra cứu kết quả, dedup và đối soát. |
| “TTL cache 30 giây bảo đảm chỉ cũ 30 giây.” | Nguồn có thể đã chậm trước khi cache nhận, hoặc cache bị kéo dài. | Định nghĩa toàn bộ đường lan truyền và cách đo độ mới. |
| “Đọc từ một replica nhanh hơn thì đủ.” | Đọc ngay sau ghi có thể thấy bản cũ. | Chốt read-your-writes nếu ca sử dụng cần, chọn đường đọc đáp ứng. |
| “Mọi API phải luôn nhất quán mạnh.” | Tăng độ phức tạp hoặc giảm khả dụng không cần thiết. | Chọn bảo đảm theo quyết định nghiệp vụ và phạm vi đối tượng. |
| “UI hiển thị mới là server đã lưu.” | Trạng thái lạc quan có thể bị nhầm là dữ liệu xác nhận. | Phân biệt trạng thái tạm ở client và trạng thái đã xác nhận ở nguồn. |
| “Chỉ cần đo p95 là đủ.” | Bỏ sót những trường hợp bị kẹt rất lâu. | Giám sát cả tỷ lệ vượt ngưỡng, trường hợp chưa xử lý và đường phục hồi. |

## 12. Bài thực hành: đồng bộ trạng thái cấp chứng chỉ

Một nền tảng học trực tuyến phát sự kiện `CourseCompleted` khi học viên hoàn thành khóa học. Dịch vụ chứng chỉ tiếp nhận để tạo chứng chỉ; khi tạo xong, hệ thống thông báo cho nền tảng học và người học thấy nút tải PDF. Việc tạo chứng chỉ có thể mất thời gian; webhook đôi khi gửi trùng, đến trễ hoặc bị mất. Nhân viên hỗ trợ cần tra cứu chính xác chứng chỉ đã phát hành hay chưa.

**Nhiệm vụ:**

1. Xác định hệ thống nguồn cho **hoàn thành khóa học**, hệ thống nguồn cho **chứng chỉ đã phát hành**, và những người quan sát của mỗi trạng thái.
2. Vẽ timeline gồm các mốc: hoàn thành khóa, tạo yêu cầu, dịch vụ chứng chỉ nhận, chứng chỉ được cấp, nền tảng học đồng bộ và nút tải hiển thị.
3. Chọn loại bảo đảm phù hợp cho: (a) học viên vừa hoàn thành khóa nhìn thấy trạng thái xử lý; (b) dịch vụ chứng chỉ không cấp hai chứng chỉ cho cùng một lần học; (c) báo cáo tháng cập nhật theo kỳ.
4. Viết hai yêu cầu đo được về thời điểm quan sát, dùng placeholder có chủ sở hữu xác nhận cho các số liệu chưa có.
5. Viết ba tiêu chí chấp nhận: thao tác lặp, webhook đến sai thứ tự, và UI vẫn đang mở khi chứng chỉ được cấp.
6. Nêu tín hiệu giám sát để phát hiện trường hợp chứng chỉ đã cấp ở nguồn nhưng người học chưa thấy nút tải.

### 12.1. Gợi ý đáp án

| Thành phần | Cách phân tích có thể chấp nhận |
| --- | --- |
| Nguồn hoàn thành khóa | Hệ thống học tập theo quy tắc đánh giá của khóa; xác nhận học viên đã hoàn thành. |
| Nguồn chứng chỉ | Dịch vụ chứng chỉ sở hữu quyết định phát hành, mã và tệp chứng chỉ. |
| Trạng thái trung gian | `REQUESTED`, `PROCESSING`, `ISSUED`, `FAILED` là mô hình minh họa; cần định nghĩa chính xác mốc chuyển trạng thái. |
| Chống cấp trùng | Định danh duy nhất theo `(learnerId, courseId, completionAttemptId)` **nếu nghiệp vụ xác nhận** một chứng chỉ cho một lần hoàn thành. |
| Đồng bộ về ứng dụng học | Webhook hoặc truy vấn API chứng chỉ, có mã sự kiện/phiên bản và cơ chế đối soát. |
| Quan sát từ UI | Chỉ hiển thị nút tải khi đã có bằng chứng `ISSUED` và URL hợp lệ; trong khi chờ hiển thị trạng thái xử lý. |
| Theo dõi độ trễ | Mốc nguồn phát hành → API học tập cập nhật, và mốc API cập nhật → UI render là hai phép đo khác nhau. |

Một yêu cầu có thể viết: “Sau khi dịch vụ chứng chỉ ghi nhận `ISSUED`, API học tập phản ánh trạng thái đó trong **[ngưỡng T được chủ nghiệp vụ xác nhận]**, với **[tỉ lệ đạt P]**, qua **[kênh đọc cụ thể]**. Khi chưa nhận kết quả, API trả `PROCESSING`; khi vượt hạn, sự kiện được đưa vào hàng đợi đối soát.” Các placeholder phải được thay bằng số liệu, quy tắc đo và người phê duyệt trước khi nghiệm thu.

## 13. Checklist trước khi chốt phạm vi và hợp đồng

- [ ] Đã chỉ rõ ai sở hữu sự thật nghiệp vụ và hệ thống nào chỉ giữ bản sao.
- [ ] Mỗi thay đổi có định nghĩa “đã tiếp nhận”, “đã hoàn tất nghiệp vụ” và “đã có thể đọc/hiển thị” khi các mốc này khác nhau.
- [ ] Nêu rõ người quan sát, tài nguyên, kênh đọc, phạm vi phiên hoặc đối tượng của từng bảo đảm nhất quán.
- [ ] Không nhầm nhất quán mạnh với độ trễ đồng bộ, hay nhầm hội tụ cuối cùng với một hạn chót thời gian.
- [ ] Xác định các ca cần read-your-writes, đọc không lùi, bảo vệ bất biến, snapshot theo kỳ hoặc dữ liệu có thể cũ.
- [ ] Cam kết thời điểm quan sát có mốc bắt đầu/kết thúc, tập mẫu, phương pháp đo và ngưỡng được xác nhận.
- [ ] HTTP response, trạng thái xử lý nghiệp vụ và kết quả trên API đọc/UI có ngữ nghĩa tách bạch.
- [ ] Có định danh sự kiện, khóa tương quan và quy tắc version/order cho từng đối tượng khi cần.
- [ ] Đã xử lý yêu cầu lặp, thông điệp trễ/trùng, mất sự kiện, xung đột, cache cũ và nguồn tạm gián đoạn.
- [ ] Có khả năng đọc lại/đối soát kết quả cuối; biết khi nào trả lỗi hoặc hiển thị dữ liệu cũ có cảnh báo.
- [ ] Bảo mật, quyền đọc và việc ghi log không làm lộ thông tin không cần thiết.
- [ ] Có tiêu chí kiểm thử xuyên hệ thống và tín hiệu giám sát để nhận biết vượt ngưỡng hoặc sai khác dữ liệu.
- [ ] Những mốc thời gian, chỉ số và ngoại lệ chưa chốt được ghi thành câu hỏi mở với người chịu trách nhiệm xác nhận.

**Ghi nhớ:** một hợp đồng API đáng tin cậy phải chỉ ra **thay đổi có hiệu lực ở đâu, ai được phép nhìn thấy nó, qua kênh nào, trong phạm vi bảo đảm nào và ở thời điểm nào**. Khi xác định rõ những điều đó, nhóm thiết kế mới có căn cứ chọn request–response hay sự kiện, cách đồng bộ dữ liệu, HTTP status, lỗi, retry, phiên bản và các cân nhắc về bảo mật, độ tin cậy, hiệu năng, tương thích phù hợp với nhu cầu tích hợp.
