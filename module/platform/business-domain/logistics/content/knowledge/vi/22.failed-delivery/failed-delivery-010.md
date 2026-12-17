# Thực hành kiểm tra lý do giao thất bại khi nhật ký không có dấu vết đến điểm giao

> **Trọng tâm bài học:** Đối chiếu bản báo giao thất bại với dấu vết đến điểm giao, bàn giao kiện và chứng cứ thu hộ để xác định quyết định nào được phép thực hiện. **Nguyên tắc cốt lõi:** Thiếu nhật ký chưa chứng minh nhân viên không đến, còn cuộc gọi không nghe máy chưa chứng minh khách vắng; phải tách sự kiện được báo, kết luận xác minh và trách nhiệm giữ kiện.

## Mục tiêu học tập

- Phân biệt kết quả nhân viên báo, kết luận xác minh và trạng thái vật lý của đúng kiện/lần giao.
- Lập dòng thời gian theo thời điểm xảy ra và thời điểm nhận, nhận diện sự kiện gửi lại và chứng cứ đến muộn.
- Đánh giá mức đủ của chứng cứ đến điểm giao và chứng cứ khách vắng mà không suy diễn từ GPS hoặc cuộc gọi riêng lẻ.
- Lập phiếu xử lý đầu-cuối gồm kết luận, người xử lý, căn cứ còn thiếu, bộ đếm lượt và bước vận hành tiếp theo.
- Kiểm chứng quy tắc giao một phần và tính chênh lệch COD từ tiền thực thu, tiền thực nộp có chứng từ.

Một bản ghi “Khách vắng” không tự chứng minh rằng nhân viên đã đến đúng địa chỉ và không gặp được người nhận. Ngược lại, thiếu sự kiện “Đã đến điểm giao” cũng chưa đủ để kết luận nhân viên không đến: thiết bị có thể mất kết nối, sự kiện có thể đến muộn hoặc hệ thống nhận nhật ký bị gián đoạn.

Bài thực hành này tập trung vào việc đối chiếu lời khai giao thất bại với hành trình kiện hàng, nhật ký quét mã và chứng cứ tại điểm giao. Kết quả cần đạt không chỉ là tìm một mã lý do hợp lý, mà là xác định điều gì đã được chứng minh, điều gì còn thiếu và nghiệp vụ nào được phép tiếp tục trong thời gian xác minh.

Toàn bộ mã, địa chỉ rút gọn, thời gian, số tiền và quy tắc dưới đây là dữ liệu minh họa cho hàng hóa thông thường trong một quy trình giao nhận hợp lệ. Các ngưỡng và cách tính lượt giao là chính sách giả định của bài, không phải chuẩn áp dụng chung cho mọi doanh nghiệp logistics.

## 1. Phạm vi kiểm tra và quy tắc của bài thực hành

### 1.1. Bốn đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong bài | Sai sót dễ gặp |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của bên gửi; có thể được đóng thành nhiều kiện | Đánh dấu cả đơn thất bại khi mới có vấn đề ở một kiện |
| Kiện hàng | Đơn vị vật lý được quét mã và bàn giao trách nhiệm | Lấy vị trí của nhân viên làm bằng chứng rằng mọi kiện trên tuyến đều đi cùng |
| Vận đơn | Hồ sơ vận chuyển liên kết bên gửi, bên nhận và danh sách kiện | Dùng trạng thái tổng của vận đơn để ghi đè lịch sử từng kiện |
| Lần giao | Một lần thực hiện giao được định danh riêng, gắn với kiện và tuyến | Đếm mỗi lần ứng dụng gửi lại sự kiện thất bại thành một lần giao mới |

Trong ca chính, mỗi đơn có một vận đơn và một kiện. Điều này chỉ để giảm số lượng dữ liệu cần đọc, không phải quan hệ bắt buộc của hệ thống thực tế. Trường hợp nhiều kiện được xét riêng ở bài thực hành 4.

### 1.2. Phân biệt kết quả hiện trường với kết luận xác minh

Cần giữ riêng ba thông tin:

- **Trạng thái vật lý của kiện:** đang thuộc trách nhiệm của ai, ở trên tuyến hay đã được nhận lại tại bưu cục.
- **Kết quả nhân viên báo:** ví dụ `FAILED`, lý do `RECIPIENT_ABSENT`.
- **Kết luận kiểm tra:** `PENDING_EVIDENCE` hoặc `VERIFIED`; nếu đã có căn cứ bác bỏ lý do thì ghi kết luận bác bỏ cùng căn cứ, không sửa âm thầm bản ghi ban đầu.

Một kiện có thể đã được nhận lại tại bưu cục trong khi lý do thất bại vẫn đang chờ chứng cứ. “Đã nhận lại bưu cục” không đồng nghĩa “đã hoàn cho người gửi”.

### 1.3. Chính sách giả định để ra quyết định

1. Một lần giao chỉ được tính là **lượt giao thất bại hợp lệ** sau khi kết quả được xác minh theo chính sách này. Báo cáo khối lượng sự kiện ứng dụng vẫn có thể ghi nhận bản báo thất bại, nhưng không được gọi đó là số lượt giao thất bại hợp lệ.
2. Với lý do **khách vắng**, cần xác nhận được nhân viên đã có mặt tại địa chỉ giao được chỉ định hoặc điểm giao thay thế đã được chấp thuận, có liên hệ/kiểm tra tại điểm giao theo quy định tuyến và không bàn giao được hàng. Nhật ký cuộc gọi không nghe máy, đứng một mình, không chứng minh khách vắng tại địa chỉ.
3. Căn cứ đến điểm giao có thể là sự kiện đến nơi gắn đúng lần giao, hoặc một bộ chứng cứ thay thế đã được người có thẩm quyền duyệt. Một chấm GPS gần địa chỉ chỉ là dấu hiệu hỗ trợ, không tự chứng minh đã gặp hoặc không gặp khách.
4. Điểm đến hợp lệ đã lưu trong hồ sơ giao của ca này. Không có yêu cầu đổi địa chỉ. Khi có đổi địa chỉ trong thực tế, phải đối chiếu phiên bản địa chỉ được duyệt tại thời điểm giao.
5. Khi thiếu chứng cứ, đặt kết luận kiểm tra là chờ xác minh; không tự đổi sang “khách từ chối”, không coi là gian lận và không tự chuyển hoàn người gửi chỉ vì bản báo thất bại đó.
6. Thuật ngữ “không tính lượt” ở đây chỉ áp dụng cho bộ đếm lượt thất bại hợp lệ. Việc giữ hay loại thời gian khỏi SLA, tính công tuyến hoặc giải quyết bồi thường là quyết định khác, không suy ra tự động từ bộ đếm này.
7. Sau khi bưu cục nhận lại kiện, việc giữ hàng hoặc phân tuyến lại phải dựa trên bàn giao vật lý và chỉ dẫn xử lý tiếp theo. Không phân kiện đang nằm tại bưu cục cho một lần giao đang chạy trên đường chỉ để hợp thức hóa nhật ký cũ.

## 2. Hồ sơ tình huống: có báo thất bại nhưng không thấy dấu vết đến nơi

### 2.1. Dữ kiện được giao

Mốc chốt kiểm tra là **18:00 ngày 16/04/2025, múi giờ UTC+07:00**. Mọi thời gian dưới đây cùng ngày và múi giờ này. Chỉ dùng các dữ kiện đã nêu; thông tin chưa có phải ghi thành yêu cầu xác minh, không tự điền.

| Trường | Giá trị |
|---|---|
| Đơn hàng | `DH-410` |
| Vận đơn | `VD-410` |
| Kiện vật lý | `K-410-01` |
| Lần giao được phân công | `LG-410-01` |
| Tuyến / nhân viên | `T-51` / `NV-07` |
| Đơn vị xuất và nhận lại cuối ngày | Bưu cục `BC-02` |
| Điểm nhận theo hồ sơ | `DC-410`, địa chỉ minh họa đã được chuẩn hóa |
| Thu hộ phải thu nếu giao thành công | 480.000 đồng cho kiện này |
| Chỉ dẫn giao | Giao cho người nhận hoặc người nhận thay được chấp thuận; không tự để hàng trước cửa |
| Lý do nhân viên báo | `RECIPIENT_ABSENT` – Khách vắng |
| Tình trạng rà soát | Chưa có người duyệt, chưa có kết luận xác minh |

Trong hồ sơ giả định, vùng gần điểm nhận được cấu hình bán kính 100 m để hỗ trợ phát hiện bất thường. Đây là ngưỡng sàng lọc nội bộ. Vị trí nằm trong vùng không thay thế chứng cứ bàn giao hoặc chứng cứ khách vắng.

### 2.2. Nhật ký sự kiện hiện có

`occurred_at` là thời điểm sự kiện được ghi nhận trên thiết bị hoặc tại hệ thống nguồn; `received_at` là thời điểm hệ thống trung tâm nhận được. Hai cột không được dùng thay cho nhau. Khoảng cách được tính đến đúng `DC-410`, không phải đến địa chỉ gần nhất trên tuyến.

| event_id | occurred_at | received_at | Sự kiện và liên kết | Chứng cứ kèm theo |
|---|---|---|---|---|
| `E-01` | 07:30 | 07:30 | `OUTBOUND_SCAN`, kiện `K-410-01`, tuyến `T-51` | Quét tại cửa xuất `BC-02` |
| `E-02` | 07:34 | 07:34 | `CUSTODY_ACCEPTED`, kiện `K-410-01`, người nhận trách nhiệm `NV-07` | Bảng kê bàn giao `BK-51`, hai phía xác nhận |
| `E-03` | 07:40 | 07:40 | `ATTEMPT_STARTED`, lần giao `LG-410-01` | Gắn đúng kiện, tuyến và địa chỉ `DC-410` |
| `E-04` | 09:08 | 09:08 | `LOCATION_SAMPLE`, nhân viên `NV-07`, tuyến `T-51` | Cách `DC-410` 2,3 km, sai số thiết bị báo 15 m |
| `E-05` | 09:12 | 09:12 | `CALL_LOG`, lần giao `LG-410-01` | Gọi số liên hệ trong hồ sơ; trạng thái không nghe máy, 0 giây đàm thoại |
| `E-06` | 09:15 | 09:15 | `FAILED`, lần giao `LG-410-01`, kiện `K-410-01`, lý do khách vắng | Vị trí đính kèm cách `DC-410` 2,2 km, sai số thiết bị báo 20 m; không có ảnh/biên nhận tại điểm giao |
| `E-06` | 09:15 | 09:17 | Gửi lại cùng sự kiện `FAILED` | Cùng `event_id`, cùng nội dung nghiệp vụ |
| `E-07` | 16:40 | 16:40 | `HUB_RETURN_RECEIVED`, kiện `K-410-01`, tại `BC-02` | Quét nhận vật lý và bảng kê nhận lại `BK-NL-51` có xác nhận hai phía |

Dữ liệu bổ sung tại mốc chốt:

- Tra cứu theo cả `LG-410-01` và `K-410-01` chưa thấy `ARRIVED`, quét mã tại điểm nhận, ghi nhận người nhận thay hay bằng chứng giao hàng (POD).
- Bộ lọc đã bao gồm sự kiện lưu trữ và sự kiện đang chờ xử lý, không chỉ dòng trạng thái cuối cùng trên màn hình điều phối.
- Ứng dụng có bản tin kết nối tại 09:00 và 09:20. Lúc 09:20 ứng dụng báo hàng đợi gửi còn 0. Tuy nhiên, chưa có biên bản kiểm tra đồng hồ thiết bị hoặc đối soát tính đầy đủ đầu cuối của luồng nhận sự kiện.
- Không có xác nhận trực tiếp của người nhận, ghi chú giải trình của nhân viên hoặc bằng chứng thay thế được duyệt.
- Chưa có chứng từ thu tiền, số tiền nhân viên khai thu của lần giao là 0 đồng. Bảng kê cuối tuyến ghi số COD phát sinh từ `K-410-01` là 0 đồng.
- Không có lệnh hoàn người gửi, không có lần giao mới và không có yêu cầu thay đổi địa chỉ được duyệt.

### 2.3. Sản phẩm cần lập cho ca mẫu

Phiếu kiểm tra đầu-cuối ở mục 4 phải giải quyết đủ các trường sau:

1. Quan hệ giữa đơn hàng, vận đơn, kiện, lần giao và người đang chịu trách nhiệm giữ hàng tại mốc chốt.
2. Những kết luận nào được chứng cứ hiện có hỗ trợ; những kết luận nào chưa thể đưa ra.
3. Quyết định đối với mã lý do khách vắng, bộ đếm lượt giao hợp lệ, trạng thái vật lý của kiện và COD.
4. Các yêu cầu bổ sung chứng cứ theo thứ tự ưu tiên, người phụ trách và điều kiện kết thúc xác minh.
5. Cách xử lý nếu sau mốc chốt có sự kiện đến nơi đồng bộ muộn hoặc có bản gửi lại của `E-06`.
6. Tối thiểu bốn tiêu chí nghiệm thu ngăn hệ thống coi mọi bản báo thất bại là một lần giao hợp lệ.

Không yêu cầu suy đoán nhân viên có động cơ gì. Sản phẩm của bài là quyết định vận hành có thể truy lại căn cứ, không phải kết luận kỷ luật.

## 3. Cách kiểm tra hồ sơ theo dòng vận hành

Sơ đồ sau mô tả luồng xét kết luận kiểm tra, không thay thế luồng bàn giao vật lý của kiện:

```mermaid
flowchart TD
    A["Tiếp nhận bản báo thất bại"] --> B{"Đúng kiện, lần giao và địa chỉ?"}
    B -->|Không| C["Giữ chờ và kiểm tra liên kết sai"]
    B -->|Có| D["Gộp gửi lại và lập dòng thời gian kép"]
    D --> E{"Đủ chứng cứ đến nơi và lý do, không còn mâu thuẫn?"}
    E -->|Chưa| F["Ghi khoảng trống, người xử lý và hạn xác minh"]
    F --> E
    E -->|Đủ| G["Người có thẩm quyền duyệt kết luận"]
    G --> H["Cập nhật một lượt hợp lệ và lưu căn cứ điều chỉnh"]
```

Trong suốt luồng này, nơi giữ kiện và COD vẫn được đối chiếu riêng theo bàn giao, POD và chứng từ tiền. Kiện đã nhận lại bưu cục không quay về trạng thái trên đường chỉ vì hồ sơ xác minh còn mở.

### 3.1. Khóa đúng phạm vi trước khi đối chiếu

Bắt đầu từ `LG-410-01`, mở ra kiện `K-410-01`, vận đơn `VD-410` và địa chỉ `DC-410` tại thời điểm được phân công. Kiểm tra lần giao thuộc `NV-07` trên `T-51` và kiện đã được bàn giao cho người đó.

Nếu chỉ tìm theo số điện thoại, có thể lấy nhầm nhật ký của đơn khác cùng khách. Nếu chỉ tìm theo vận đơn, có thể lấy bằng chứng của kiện khác. Nếu chỉ tìm theo nhân viên, vị trí đứng gần địa chỉ của một đơn không chứng minh nhân viên đang xử lý kiện được kiểm tra.

Trong ca này, quét cửa xuất cộng với bảng kê hai phía đủ hỗ trợ việc xác định trách nhiệm giữ kiện đã chuyển sang nhân viên. Chỉ một sự kiện phân tuyến trên phần mềm sẽ không đủ để xác nhận điều đó.

### 3.2. Lập dòng thời gian kép và gộp bản gửi lại

Sắp xếp theo thời điểm nghiệp vụ để hiểu diễn biến, đồng thời giữ thứ tự nhận để biết hệ thống đã biết gì tại mỗi mốc quyết định. Sự kiện nhận sau không mặc nhiên là sự kiện xảy ra sau.

Bản `E-06` nhận lúc 09:17 là lần truyền lại, không phải lần giao thứ hai. Sau khi gộp theo `event_id` trong phạm vi nguồn phát hợp lệ, vẫn giữ dấu vết hai lần nhận để phục vụ kiểm tra đồng bộ. Nếu cùng mã sự kiện nhưng nội dung khác nhau, phải ghi nhận xung đột; không tùy tiện chọn bản cuối rồi bỏ bản trước.

Trong ca chính chưa có dấu hiệu thời gian đến muộn lớn, nhưng hai bản tin kết nối và hàng đợi bằng 0 chỉ là thông tin hỗ trợ. Chúng chưa chứng minh rằng thiết bị không hề mất kết nối, đồng hồ luôn đúng hoặc một sự kiện đã tạo chắc chắn được lưu và nhận đầy đủ.

### 3.3. Đối chiếu ba lớp chứng cứ

| Lớp cần kiểm tra | Câu hỏi nghiệp vụ | Căn cứ phù hợp | Điều không thể suy ra riêng từ căn cứ đó |
|---|---|---|---|
| Kiện đi cùng tuyến | Ai nhận kiện, từ đâu, có bàn giao lại chưa? | Quét kiện, bảng kê có hai phía xác nhận, lần nhận lại | Quét xuất không chứng minh đã đến địa chỉ khách |
| Có mặt tại điểm giao | Có đến đúng địa chỉ và đúng lần giao không? | Sự kiện đến nơi có liên kết; vị trí đủ chất lượng; chứng cứ tại điểm giao được duyệt | GPS gần địa chỉ không chứng minh đã bấm chuông, gặp người nhận hoặc giao được kiện |
| Không bàn giao được vì khách vắng | Lý do có phù hợp với những gì đã xảy ra tại điểm giao không? | Ghi nhận liên hệ/kiểm tra tại điểm giao, người thực hiện, thời điểm và chứng cứ theo chính sách | Một cuộc gọi không nghe máy không chứng minh người nhận vắng nhà |

Ngoài ba lớp trên, cần đối chiếu dấu vết mâu thuẫn: POD đã tồn tại, xác nhận đổi địa chỉ, kiện đã nằm ở bưu cục khác, hoặc nhật ký đến nơi thuộc lần giao cũ. Chứng cứ bổ sung chỉ có giá trị khi liên kết đúng đối tượng và không bị mâu thuẫn chưa giải quyết.

Không nên đặt một thứ bậc máy móc kiểu “GPS luôn thắng lời khai”. GPS có sai số và có thể gắn sai sự kiện; lời xác nhận cũng có thể nhầm lần giao. Tổ hợp nguồn độc lập, liên kết rõ và thời gian phù hợp mới giúp củng cố kết luận.

### 3.4. Phân loại kết quả kiểm tra

Có thể dùng bảng quyết định sau cho chính sách giả định của bài:

| Có chứng cứ đến đúng điểm giao? | Có căn cứ phù hợp với lý do khách vắng? | Có mâu thuẫn chưa giải quyết? | Kết luận |
|---|---|---|---|
| Có, đã kiểm tra liên kết | Có | Không | Xác minh lý do khách vắng; được tính một lượt hợp lệ |
| Có | Chưa có | Không | Chờ bổ sung căn cứ của lý do; chưa tính lượt hợp lệ |
| Chưa đủ hoặc chưa rõ | Có cuộc gọi không nghe máy | Có hoặc không | Chờ chứng cứ đến nơi; không lấy cuộc gọi thay thế |
| Chưa đủ | Chưa đủ | Không | Chờ xác minh; thiếu nhật ký không đồng nghĩa đã chứng minh nhân viên không đến |
| Có hoặc không | Có chứng cứ rõ cho thấy mã lý do không phù hợp | Không còn tranh chấp về căn cứ bác bỏ | Bác bỏ mã lý do; chỉ ghi lý do thay thế khi đủ căn cứ và được duyệt |
| Bất kỳ | Bất kỳ | Có | Giữ hồ sơ kiểm tra mở, nêu chính xác mâu thuẫn và người xử lý |

“Chờ xác minh” không phải mã lý do giao thất bại mới. Đó là kết luận kiểm tra đi kèm bản báo, để hệ thống không biến thiếu dữ liệu thành một khẳng định sai về khách hàng.

## 4. Sản phẩm mẫu: phiếu kiểm tra hoàn chỉnh cho ca chính

### 4.1. Các kết luận có thể đưa ra tại 18:00

| Nội dung | Kết luận và căn cứ |
|---|---|
| Kiện đã được giao trách nhiệm cho tuyến chưa? | Có. `E-01`, `E-02` và `BK-51` liên kết đúng kiện, tuyến, người nhận trách nhiệm |
| Có một bản báo thất bại không? | Có một sự kiện nghiệp vụ `E-06`, được nhận hai lần. Không phải hai lần giao |
| Có đủ căn cứ nhân viên đến `DC-410` không? | Chưa đủ. Không có dấu vết đến nơi; hai vị trí hiện có ở cách địa chỉ trên 2 km |
| Có chứng minh chắc chắn nhân viên không đến không? | Không. Vẫn cần kiểm tra tính đầy đủ nhật ký, đồng hồ và chứng cứ thay thế |
| Khách vắng có được xác minh không? | Chưa. Cuộc gọi không nghe máy không chứng minh đã đến điểm giao hoặc khách vắng tại đó |
| Kiện đang thuộc trách nhiệm ai lúc 18:00? | `BC-02`, căn cứ quét nhận vật lý và bảng kê hai phía lúc 16:40 |
| Đã giao cho người nhận hoặc hoàn người gửi chưa? | Chưa có căn cứ cho cả hai. Chỉ xác nhận được kiện đã nhận lại bưu cục |
| COD đã trở thành tiền phải nộp từ lần giao này chưa? | Chưa. Chưa có giao thành công hoặc thu thực tế được chứng minh; ghi nhận hiện tại là chưa thu, không phải miễn thu |

Khoảng cách 2,2 km cùng sai số báo 20 m là dấu hiệu đáng kiểm tra, vì không phù hợp với vùng sàng lọc 100 m. Nhưng đó vẫn là vị trí gắn với thời điểm báo thất bại, không phải bản ghi liên tục toàn bộ hành trình. Không được diễn giải thành “nhân viên chưa từng đến điểm giao”.

### 4.2. Quyết định xử lý đề xuất

- Giữ nguyên sự kiện thô `FAILED / RECIPIENT_ABSENT` do nhân viên báo, gồm nguồn, thời gian và chứng cứ gốc.
- Gắn kết luận kiểm tra cho `LG-410-01` là `PENDING_EVIDENCE`; nêu thiếu căn cứ đến điểm giao và căn cứ khách vắng, kèm dấu hiệu vị trí cách xa địa chỉ.
- Tại mốc chốt, `LG-410-01` chưa đóng góp vào bộ đếm lượt giao thất bại hợp lệ. Báo cáo thô có thể hiện một bản báo thất bại đang chờ xác minh, không xóa dấu vết đó.
- Trạng thái vật lý của `K-410-01` là tại `BC-02` chờ xử lý tiếp; không đặt lại là đang trên tuyến chỉ vì lần giao còn chờ xác minh.
- Chưa thực hiện chuyển hoàn người gửi dựa trên bản báo này. Điều phối xem chỉ dẫn giữ hàng hoặc phân tuyến lại; nếu tạo lần giao mới phải cấp mã mới và bàn giao kiện thực tế.
- COD hiện ghi “chưa thu”, 0 đồng thu thực tế được khai báo. Khoản 480.000 đồng vẫn gắn với điều kiện bàn giao theo hồ sơ, không ghi là đã thanh toán, không ghi là thiếu tiền nộp 480.000 đồng.

Không nên hiển thị cho người gửi một khẳng định dứt khoát “khách vắng tại địa chỉ” khi hồ sơ mới đang chờ xác minh. Nội dung tra cứu có thể là “Chưa giao được, đang xác minh kết quả lần giao” theo chính sách thông báo của doanh nghiệp. Trạng thái kiểm tra nội bộ và thông điệp bên ngoài cần nhất quán về mức độ chắc chắn.

### 4.3. Ba lựa chọn thiết kế và lý do

1. **Giữ ba lớp dữ liệu riêng:** Bản báo gốc `E-06` phản ánh lời báo của nhân viên; `PENDING_EVIDENCE` phản ánh mức chứng minh; `E-07` xác lập nơi giữ kiện hiện tại. Thiết kế này cho phép bưu cục xử lý kiện thật mà không phải chờ kết luận lý do, cũng không biến lời báo chưa duyệt thành sự thật đã xác minh.
2. **Đếm theo lần giao được duyệt, không theo số lần nhận:** Khóa lần giao `LG-410-01` và định danh sự kiện giúp bản gửi lại không tạo thêm lượt. Khi bổ sung chứng cứ, bộ đếm được tính lại từ kết luận hiệu lực của lần giao, thay vì cộng thêm mỗi lần người duyệt mở hồ sơ.
3. **Tách nghĩa vụ COD khỏi dòng tiền đã thu:** 480.000 đồng là số tiền chỉ phát sinh thu theo điều kiện giao, không phải khoản nhân viên đương nhiên phải nộp khi kiện chưa giao. Đối soát tiền cần chứng từ thu và nộp, tránh ghi thiếu quỹ chỉ vì còn giá trị COD trên vận đơn.

Nhánh biên của sản phẩm là chứng cứ đến muộn ở mục 5: phải mở lại việc đánh giá, giữ bản chốt 18:00 và không đảo ngược lần bưu cục nhận lại kiện.

### 4.4. Phiếu yêu cầu bổ sung chứng cứ

| Ưu tiên | Việc cần làm trong quy trình giả định | Bên xử lý | Điều kiện đủ để đánh giá tiếp |
|---|---|---|---|
| 1 | Kiểm tra kiện đã nhận lại, đối chiếu mã quét và bảng kê | Giám sát `BC-02` | Xác nhận đúng kiện, thời điểm, người giao và người nhận trách nhiệm |
| 2 | Tìm sự kiện lưu cục bộ/chưa đồng bộ, kiểm tra đồng hồ, định danh thiết bị và tính đầy đủ luồng nhận | Hỗ trợ ứng dụng phối hợp vận hành | Có dữ liệu gốc hoặc kết luận cụ thể phần nào không thể khôi phục; không chỉ trả lời “hệ thống bình thường” |
| 3 | Yêu cầu giải trình đến địa chỉ nào, lúc nào, lý do thiếu dấu vết và chứng cứ gắn đúng lần giao | Giám sát tuyến làm việc với nhân viên | Chứng cứ có liên kết đối tượng và nguồn kiểm tra được; không chỉ một ghi chú mới nhập sau sự việc |
| 4 | Đối chiếu xác nhận liên quan đến lần giao nếu cần và được phép theo quy trình chăm sóc khách hàng | Bộ phận có thẩm quyền liên hệ khách | Phân biệt khách không nghe máy với khách xác nhận không có mặt; không hỏi dẫn dắt |
| 5 | Duyệt kết luận, điều chỉnh trường nghiệp vụ và quyết định xử lý kiện | Người có quyền duyệt ngoại lệ | Ghi được căn cứ, người duyệt, thời điểm, ảnh hưởng tới lượt giao và bước tiếp theo |

Giả sử doanh nghiệp yêu cầu phản hồi đầu tiên trước 10:00 ngày làm việc tiếp theo. Nếu hết hạn vẫn không đủ chứng cứ, phải chuyển cấp và áp dụng chính sách đóng hồ sơ thiếu chứng cứ đã được phê duyệt. Không tự coi hết hạn là xác nhận khách vắng. Thời hạn chờ cũng không được làm mất kiểm soát kiện đang nằm tại bưu cục.

Chỉ truy cập dữ liệu vị trí và liên hệ cần cho lần giao đang kiểm tra, theo phân quyền. Không xuất toàn bộ lịch sử di chuyển của nhân viên hay thông tin người nhận sang bảng chia sẻ rộng để giải một ca riêng lẻ.

## 5. Xử lý chứng cứ đến muộn và việc sửa kết luận

### 5.1. Có sự kiện đến nơi đồng bộ sau mốc chốt

Giả sử lúc 19:10 hệ thống nhận `E-08`, có `occurred_at = 09:10`, loại `ARRIVED`, gắn `LG-410-01`, `K-410-01` và `DC-410`. Vị trí cách điểm nhận 35 m, sai số báo 18 m; ứng dụng ghi cờ lưu ngoại tuyến.

Đây là dữ liệu mới của cùng ca, chưa phải kết luận mới. Cần kiểm tra:

1. Định danh nguồn có phù hợp với thiết bị được phân công, thời gian có đáng tin và có dấu vết lưu ngoại tuyến tương ứng không?
2. Cờ ngoại tuyến lúc 09:10 có thể cùng tồn tại với bản tin kết nối 09:00 và 09:20 không? Có thể, vì hai bản tin không mô tả toàn bộ khoảng giữa. Tuy vậy vẫn phải làm rõ vì sao 09:20 hàng đợi báo 0 mà sự kiện tới 19:10 mới được nhận.
3. `ARRIVED` thuộc lần giao đang xét hay lần giao khác; tọa độ có dựa trên địa chỉ cũ hoặc vị trí được tái sử dụng không?
4. Có đủ căn cứ kiểm tra/liên hệ tại điểm giao theo chính sách hay mới chỉ xác nhận được khả năng có mặt gần địa chỉ?

Nếu chỉ mới xác minh được dấu vết đến nơi thì giải quyết được một khoảng trống, chưa tự động xác minh lý do khách vắng. Nếu bộ chứng cứ bổ sung đầy đủ và không còn mâu thuẫn, người duyệt mới chuyển kết luận thành `VERIFIED`. Bộ đếm có thể tăng từ 0 lên 1, không tăng thành 2. Bản chốt 18:00 vẫn phải truy được là kết luận theo dữ liệu biết tại thời điểm đó; bản điều chỉnh cần nêu dữ liệu mới nhận lúc 19:10.

Việc xác minh muộn không được làm đảo trạng thái vật lý từ “đã nhận lại `BC-02`” thành “đã đến điểm giao”. Sự kiện đến nơi thuộc diễn biến buổi sáng, trong khi lần nhận lại buổi chiều vẫn có hiệu lực.

### 5.2. Khi có căn cứ bác bỏ mã lý do

Nếu kiểm tra độc lập xác nhận thiết bị gắn sai lần giao hoặc kiện thực tế bị để lại bưu cục từ trước khi tuyến xuất, phải xử lý mâu thuẫn cả chuỗi bàn giao, không chỉ đổi nhãn khách vắng. Trong ca chính chưa có dữ kiện đó, vì vậy không được tự kết luận như vậy.

Khi sửa kết luận, bản ghi điều chỉnh tối thiểu cần có:

```text
review_id: RV-410-01
attempt_id: LG-410-01
parcel_id: K-410-01
original_event_id: E-06
reported_reason: RECIPIENT_ABSENT
review_result: PENDING_EVIDENCE
reason_for_review: Thiếu chứng cứ đến DC-410; vị trí khi báo cách 2,2 km
physical_state_basis: E-07 / BK-NL-51
valid_failed_attempt_count_delta: 0
reviewed_by: null
reviewed_at: null
evidence_refs: [E-01, E-02, E-04, E-05, E-06, E-07, BK-51, BK-NL-51]
next_action: Xác minh nhật ký và xử lý kiện đang tại BC-02
```

Mẫu trên mô tả kết luận chờ của ca chính, không phải lệnh sửa hệ thống; hai trường duyệt để null vì tại mốc chốt chưa có người duyệt. Khi có kết luận mới, tạo phiên bản điều chỉnh hoặc bản ghi duyệt tiếp theo liên kết về cùng hồ sơ; không sửa thời gian tiếp nhận chứng cứ để giả vờ rằng hệ thống đã biết chứng cứ ngay từ buổi sáng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Không thấy `ARRIVED` nên kết luận nhân viên không đến | Nhầm thiếu dữ liệu với bằng chứng phủ định; có thể bỏ sót dữ liệu ngoại tuyến hoặc liên kết sai | Sai: “Không đến”. Đúng: “Chưa đủ chứng cứ đến nơi”; kiểm tra nguồn, thời gian, luồng nhận và chứng cứ thay thế được duyệt |
| Dùng cuộc gọi không nghe máy để xác minh khách vắng | Cuộc gọi không xác lập vị trí thực hiện hay sự hiện diện của người nhận; dễ ghi sai trách nhiệm khách | Chỉ dùng cuộc gọi như một thành phần; yêu cầu thêm căn cứ đến đúng điểm và kiểm tra tại điểm theo chính sách |
| Mỗi lần nhận `FAILED` lại cộng một lượt | Coi truyền lại là nghiệp vụ mới, làm tăng số lượt và có thể kích hoạt chuyển hoàn sai | Gộp theo định danh nguồn/sự kiện hợp lệ, lưu các lần nhận; đếm đúng một lần giao đã duyệt, đưa cùng mã khác nội dung vào xử lý xung đột |
| Cho sự kiện nhận sau ghi đè trạng thái hiện tại | Đồng nhất `received_at` với thứ tự xảy ra; kiện đã về bưu cục lại hiện ở điểm giao | Giữ hai trục thời gian; đánh giá chứng cứ muộn theo lần giao cũ, giữ hiệu lực lần bàn giao vật lý xảy ra sau |
| Gán “khách vắng” cho cả vận đơn dù một kiện có POD | Dùng cấp tổng thay cấp kiện; mất kết quả giao một phần và chứng cứ của kiện đã giao | Lưu kết quả từng kiện/lần giao, tổng hợp giao một phần; giữ POD của kiện A và xét lý do riêng cho kiện B |
| Lấy COD cả vận đơn trừ tiền nộp để tính thiếu quỹ | Nhầm tiền chưa thu với tiền đã thu nhưng thiếu nộp; quy trách nhiệm sai | Đối chiếu biên nhận thu với xác nhận nộp và khoản điều chỉnh được duyệt; ca `VD-520` là 350.000 − 330.000 = 20.000 đồng, tách 250.000 đồng chưa thu |

## Bài thực hành

Bốn bài sau độc lập với ca `DH-410` và độc lập với nhau, dùng chính sách giả định ở mục 1. Không cộng lượt hoặc COD giữa các bài. Mỗi bài yêu cầu ghi căn cứ và mức chắc chắn của kết luận, không suy đoán động cơ nhân viên.

### Bài 1. Lập quyết định cơ bản khi chưa có chứng cứ đến nơi

**Đầu vào:** Tại mốc chốt 17:30, kiện `K-810-01` thuộc vận đơn một kiện `VD-810` đã được bàn giao cho tuyến. Lần giao `LG-810-01` có đúng một báo cáo `FAILED / RECIPIENT_ABSENT` lúc 10:00, kèm cuộc gọi không nghe máy. Đã tìm theo đúng lần giao và kiện nhưng chưa có `ARRIVED` hoặc chứng cứ thay thế; chưa kết luận được tính đầy đủ của nhật ký. Kiện được `BC-03` quét nhận lại lúc 16:50 với bảng kê hai phía. COD theo kiện 120.000 đồng; không có POD, nhân viên khai thu 0 và bảng kê COD ghi 0. Không có chỉ dẫn hoàn người gửi.

**Yêu cầu đầu ra:** Lập phiếu năm dòng: kết luận lý do, số lượt thất bại hợp lệ, nơi giữ kiện, COD và việc cần xác minh tiếp. Với mỗi dòng nêu căn cứ; trả lời có được kết luận nhân viên chắc chắn không đến hay tự chuyển hoàn không.

<details>
<summary>Đáp án gợi ý bài 1</summary>

**Đáp án bài 1:**

| Trường phiếu | Kết quả và lý do |
|---|---|
| Kết luận lý do | `PENDING_EVIDENCE`; cuộc gọi không chứng minh đến nơi hoặc khách vắng |
| Lượt thất bại hợp lệ | 0 tại mốc chốt; có một bản báo nhưng chưa được xác minh |
| Nơi giữ kiện | `BC-03`, dựa trên quét nhận và bảng kê lúc 16:50; không còn thuộc trạng thái đang trên tuyến |
| COD | Chưa thu, ghi nhận thực tế hiện có 0; 120.000 đồng chưa thu không phải tiền đã thu nhưng thiếu nộp |
| Xác minh tiếp | Giám sát phối hợp hỗ trợ ứng dụng đối chiếu nhật ký nguồn, đồng hồ và chứng cứ gắn đúng lần giao; đặt người xử lý và hạn theo chính sách, chưa tự duyệt khách vắng |

Không đủ căn cứ kết luận nhân viên chắc chắn không đến, vì chưa chứng minh nhật ký đầy đủ và không có chứng cứ phủ định khác. Không tự chuyển hoàn: bản báo chưa duyệt và hồ sơ không có chỉ dẫn hoàn; việc giữ hoặc phân tuyến lại cần theo chỉ dẫn và bàn giao thực tế.

</details>

### Bài 2. Tọa độ gần nhưng chứng cứ yếu

Lần giao độc lập `LG-740-01` được nhân viên báo `FAILED / RECIPIENT_ABSENT`, có vị trí cách điểm nhận 60 m, nhưng sai số thiết bị báo 800 m, không có quét tại điểm nhận hoặc chứng cứ thay thế. Chỉ có một cuộc gọi không nghe máy. Vùng sàng lọc của bài này là 100 m; chưa có người duyệt hoặc chứng cứ khác.

**Yêu cầu đầu ra:** Kết luận có xác nhận được đến nơi hay không; giải thích tác động của sai số 800 m; nêu một nhóm chứng cứ cần bổ sung và quy tắc với bộ đếm lượt.

<details>
<summary>Đáp án gợi ý bài 2</summary>

**Đáp án bài 2:** Khoảng cách danh nghĩa nằm trong vùng 100 m không đủ để xác nhận đến nơi. Sai số báo lớn hơn nhiều vùng sàng lọc khiến tọa độ chỉ có giá trị yếu. Không tự điều chỉnh điểm GPS cho “khớp” địa chỉ. Tiếp tục chờ chứng cứ và xử lý kiện theo bàn giao thực tế. Cần đối chiếu quét tại điểm nhận hoặc bộ chứng cứ thay thế gắn đúng lần giao, thời gian và địa chỉ được người có quyền duyệt; cuộc gọi riêng lẻ chưa đủ. Kết luận vẫn chờ xác minh và chưa tăng lượt thất bại hợp lệ, vì cả căn cứ đến nơi lẫn khách vắng chưa đạt chính sách.

</details>

### Bài 3. Dữ liệu nhận sai thứ tự và gửi trùng

Lần giao độc lập `LG-630-01` có bộ chứng cứ đã được xác minh: sự kiện đến nơi xảy ra 10:20, ghi nhận khách vắng tại điểm giao xảy ra 10:24, thất bại xảy ra 10:25. Do mất kết nối, hệ thống nhận thất bại trước lúc 10:26, rồi mới nhận hai sự kiện trước đó lúc 11:00. Sự kiện thất bại được gửi lại lúc 11:02 với cùng định danh.

**Yêu cầu đầu ra:** Lập bảng quyết định tại 10:26, 11:00 và 11:02, gồm kết luận kiểm tra và số lượt hợp lệ. Nêu vì sao không đảo trạng thái giữ kiện nếu có lần bưu cục nhận lại trước 11:00.

<details>
<summary>Đáp án gợi ý bài 3</summary>

**Đáp án bài 3:**

| Mốc hệ thống nhận dữ liệu | Kết luận và số lượt hợp lệ |
|---|---|
| 10:26 | Chờ chứng cứ; 0 lượt vì hiện chỉ có bản báo thất bại |
| 11:00 | Sau khi kiểm tra và duyệt bộ chứng cứ như đầu vào: đã xác minh; 1 lượt |
| 11:02 | Giữ kết luận đã xác minh; 1 lượt vì chỉ nhận lại cùng sự kiện |

- Lúc 10:26 hệ thống có thể tạm giữ kết luận chờ chứng cứ thay vì xác minh ngay hoặc bác bỏ vĩnh viễn.
- Sau đối chiếu nguồn và thời gian lúc 11:00, có thể xác minh một lượt giao hợp lệ nếu đủ chính sách. Với bộ chứng cứ đã xác minh như đầu vào, kết luận lúc này là đã xác minh và bộ đếm là 1; lúc 10:26 là chờ chứng cứ, bộ đếm 0. Không bắt buộc thứ tự nhận phải trùng thứ tự thực hiện.
- Lúc 11:02 chỉ ghi nhận gửi lại, không tạo lần giao mới và không tăng thêm lượt: bộ đếm vẫn là 1.
- Nếu trước lúc 11:00 kiện đã được nhận lại bưu cục, xử lý muộn không được kéo trạng thái vật lý của kiện trở về buổi sáng.

</details>

### Bài 4. Thiết kế kết quả giao một phần và đối soát COD

Đơn `DH-520`, vận đơn `VD-520` có hai kiện `K-520-A` và `K-520-B`, cùng địa chỉ nhận. Hồ sơ đã cho phép giao từng kiện và phân bổ COD như sau:

| Kiện | Lần giao | Kết quả có chứng cứ | COD theo kiện | Thu thực tế |
|---|---|---|---:|---:|
| `K-520-A` | `LG-520-A1` | 14:05: giao thành công, POD của người nhận được phép nhận, có biên nhận tiền | 350.000 đồng | 350.000 đồng |
| `K-520-B` | `LG-520-B1` | 14:06: người nhận từ chối vì bao bì rách; có ghi nhận từ chối gắn kiện được người nhận xác nhận và ảnh bao bì | 250.000 đồng | 0 đồng |

Ứng dụng lại phát bản báo cấp vận đơn “Khách vắng” lúc 14:07. Không có sự kiện `ARRIVED` riêng cho `K-520-B`. `K-520-B` được quét nhận lại bưu cục lúc 17:00. Bảng kê COD tuyến đã chốt nhận 330.000 đồng từ nhân viên, không có khoản khấu trừ hay lần nộp khác được duyệt.

**Yêu cầu đầu ra:** Lập bảng kết quả từng kiện và trạng thái tổng vận đơn; đánh giá mã khách vắng và bộ chứng cứ thay thế; tính tiền thực thu, thực nộp, chênh lệch cần đối soát và COD chưa thu. Viết hai tiêu chí Given–When–Then ngăn ghi đè POD và tính sai COD.

<details>
<summary>Đáp án gợi ý bài 4</summary>

**Đáp án bài 4:**

| Đối tượng | Kết quả / trách nhiệm tại mốc chốt |
|---|---|
| `K-520-A` / `LG-520-A1` | Đã giao, có POD và biên nhận; không đổi thành thất bại |
| `K-520-B` / `LG-520-B1` | Chưa giao, đã nhận lại bưu cục; lý do từ chối cần ghi đúng cấp và qua duyệt chứng cứ |
| `VD-520` | Giao một phần; mã khách vắng cấp tổng không phù hợp |

- Không thiếu `ARRIVED` mà bỏ qua POD và chứng cứ từ chối gắn đúng địa chỉ, thời điểm, kiện. Bộ chứng cứ này cần được kiểm tra như phương án thay thế theo chính sách; không chấp nhận hoặc bác bỏ chỉ dựa vào một loại sự kiện.
- `K-520-A` đã giao; không ghi đè thành thất bại theo trạng thái tổng. `K-520-B` chưa giao và đã nhận lại bưu cục. Kết quả tổng là giao một phần, không phải toàn bộ vận đơn giao thành công hoặc toàn bộ khách vắng.
- Mã lý do khách vắng cấp vận đơn không phù hợp với bộ chứng cứ đã nêu. Điều chỉnh ở đúng cấp kiện/lần giao, giữ nguyên bản báo sai để truy vết. Không dùng ảnh bao bì riêng lẻ làm bằng chứng khách từ chối nếu thiếu ghi nhận từ chối đã xác nhận như dữ kiện bài cho.
- COD dự kiến cả đơn là 600.000 đồng, nhưng tiền thực thu đã được chứng minh là 350.000 đồng. Chênh lệch phải đối soát là **350.000 − 330.000 = 20.000 đồng**, không phải 270.000 đồng. Khoản 250.000 đồng của kiện chưa giao là khoản chưa thu, không phải tiền đã thu nhưng thiếu nộp.
- POD là chứng cứ bàn giao, không mặc nhiên là chứng cứ thu tiền; ca này kết luận tiền thu được vì có thêm biên nhận. Phân luồng kiểm tra chênh lệch COD riêng, không đổi kết quả giao của kiện A để làm số tiền khớp.

Hai tiêu chí mẫu:

1. **Given** kiện A có POD hợp lệ và kiện B có chứng cứ từ chối, **When** bản báo khách vắng cấp vận đơn được tiếp nhận, **Then** giữ A đã giao, B chưa giao và tổng vận đơn giao một phần; bản báo mâu thuẫn được đưa đi duyệt, không ghi đè POD.
2. **Given** biên nhận thu 350.000 đồng và bảng kê xác nhận nộp 330.000 đồng, không có điều chỉnh được duyệt, **When** chốt đối soát, **Then** ghi chênh lệch 20.000 đồng và 250.000 đồng chưa thu ở hai trường riêng, không đổi kết quả giao để khớp số tiền.

</details>

## 6. Tiêu chí nghiệm thu cho quy tắc xử lý

Các tiêu chí dưới đây kiểm tra tác động tới điều phối, số lượt giao, trách nhiệm giữ hàng và COD, không chỉ kiểm tra một nhãn trạng thái trên màn hình.

| Mã | Dữ kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| `AC-01` | Nhận `E-06`, chưa có dấu vết đến điểm giao hoặc chứng cứ thay thế | Lưu bản báo gốc; kết luận chờ xác minh; không tăng lượt thất bại hợp lệ; hiện rõ căn cứ còn thiếu |
| `AC-02` | Nhận lại `E-06` với cùng định danh và nội dung | Có dấu vết nhận lại nhưng không sinh lần giao mới, không tăng lượt và không lặp tác động vận hành |
| `AC-03` | Nhận sự kiện đến nơi muộn, liên kết đúng lần giao nhưng chưa đủ căn cứ khách vắng | Bổ sung chứng cứ, giữ phần lý do còn chờ; không tự xác minh chỉ vì đã có `ARRIVED` |
| `AC-04` | Bộ chứng cứ đến muộn đầy đủ, được duyệt hợp lệ | Xác minh đúng một lần giao; ghi người duyệt, thời điểm và nguồn; bộ đếm tăng tối đa một lần cho lần giao đó |
| `AC-05` | Sự kiện đến nơi xảy ra buổi sáng nhưng nhận sau sự kiện bưu cục nhận lại buổi chiều | Dòng thời gian thể hiện đúng hai mốc; vị trí/trách nhiệm hiện tại vẫn là bưu cục |
| `AC-06` | Tọa độ trong vùng 100 m nhưng sai số báo 800 m | Không tự xác nhận đến nơi; nêu vấn đề chất lượng chứng cứ |
| `AC-07` | Sự kiện đến nơi liên kết kiện hoặc lần giao khác | Không dùng để hợp thức hóa lần giao đang kiểm tra; chuyển kiểm tra liên kết sai |
| `AC-08` | Hai kiện trong một vận đơn có kết quả khác nhau như ca `VD-520` | Giữ kết quả từng kiện, trạng thái tổng giao một phần; không ghi đè POD của kiện đã giao |
| `AC-09` | Ca `VD-520`: thu có biên nhận 350.000 đồng, nộp được xác nhận 330.000 đồng | Lập chênh lệch 20.000 đồng; 250.000 đồng của kiện chưa giao vẫn là chưa thu; không đổi kết quả giao để bù tiền |
| `AC-10` | Không đủ chứng cứ sau hạn xử lý nội bộ | Có chuyển cấp/đóng theo chính sách đã duyệt; không tự xác nhận khách vắng hoặc tự hoàn người gửi do hết hạn |
| `AC-11` | Người không có quyền yêu cầu đổi kết luận kiểm tra | Không cho thay kết luận; vẫn giữ nguyên hồ sơ chứng cứ, có dấu vết yêu cầu theo chính sách phân quyền |
| `AC-12` | Chưa đủ chứng cứ nhưng kiện đã nhận lại bưu cục | Hiển thị tách bạch nơi giữ kiện và kết luận kiểm tra; điều phối không tưởng kiện vẫn đang trên đường |

Để kiểm thử đầy đủ tác động, hãy đọc lại cả màn hình điều phối, lịch sử kiện, bộ đếm lượt, bảng kê nhận lại và bảng kê COD sau mỗi ca. Một giao diện hiển thị đúng nhưng báo cáo tự động vẫn tính hai lượt từ bản gửi trùng chưa được coi là đạt.

## Câu hỏi tự kiểm tra

1. Vì sao nơi giữ kiện hiện tại không nên dùng chung một trường với kết luận xác minh lý do thất bại?
2. Có sự kiện `ARRIVED` hợp lệ đã đủ để xác minh khách vắng chưa? Vì sao?
3. Khác biệt giữa một mã sự kiện được nhận hai lần và hai lần giao có mã riêng là gì?
4. Hai cột `occurred_at` và `received_at` giúp giải thích hai câu hỏi nghiệp vụ khác nhau nào?
5. POD có thay thế biên nhận thu COD được không, kể cả khi cả hai cùng thuộc một lần giao?
6. Tại sao cần giữ bản chốt “đã biết đến 18:00” khi duyệt điều chỉnh từ chứng cứ nhận lúc 19:10?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Đáp án câu 1:** Nơi giữ kiện theo bàn giao vật lý, còn kết luận xác minh theo mức đủ chứng cứ. Kiện có thể đã về bưu cục trong khi lý do vẫn chờ; gộp hai việc sẽ làm điều phối tìm sai người giữ hoặc phải xác minh vội để nhận hàng về.
2. **Đáp án câu 2:** Chưa đủ. `ARRIVED` chỉ hỗ trợ việc có mặt đúng điểm sau khi kiểm tra liên kết và chất lượng; còn cần căn cứ kiểm tra/liên hệ tại điểm để chứng minh không bàn giao được do khách vắng, không có mâu thuẫn và được duyệt theo chính sách.
3. **Đáp án câu 3:** Nhận lại cùng định danh và nội dung là truyền lại của một sự kiện, không tạo lượt mới. Hai lần giao là hai nghiệp vụ có định danh và phân công riêng, nhưng từng lần vẫn phải đạt điều kiện xác minh trước khi được tính hợp lệ; không chỉ dựa vào số mã.
4. **Đáp án câu 4:** `occurred_at` dùng dựng diễn biến nghiệp vụ, sau khi kiểm tra đồng hồ/nguồn; `received_at` cho biết hệ thống biết sự kiện từ khi nào. Nhờ đó có thể tái dựng quyết định tại mốc chốt mà không để dữ liệu nhận muộn ghi đè sai trạng thái vật lý mới hơn.
5. **Đáp án câu 5:** Không mặc nhiên thay thế. POD chứng minh bàn giao hàng, còn biên nhận/chứng từ thu xác nhận dòng tiền; có thể liên kết hai loại chứng cứ nhưng không được suy ra tiền đã thu chỉ từ POD.
6. **Đáp án câu 6:** Bản chốt lưu căn cứ của quyết định lúc đó; bản điều chỉnh giải thích tác động của dữ liệu mới. Giữ cả hai giúp kiểm toán truy vết mà không sửa quá khứ như thể chứng cứ đã có từ đầu hoặc tăng bộ đếm thêm lần nữa.

</details>

## Checklist nghiệm thu

- [ ] Phiếu xác định đủ đơn, vận đơn, kiện, lần giao, tuyến và phiên bản địa chỉ; không dùng bằng chứng của kiện/lần giao khác.
- [ ] Quét xuất, bàn giao cho tuyến và nhận lại được đối chiếu với xác nhận vật lý; chỉ rõ bên giữ kiện tại mốc chốt.
- [ ] Dòng thời gian lưu cả thời điểm xảy ra và nhận; bản gửi lại cùng nội dung không tạo thêm lần giao hoặc lượt hợp lệ.
- [ ] Xung đột cùng mã khác nội dung được giữ dấu vết và chuyển xử lý, không tự chọn bản cuối.
- [ ] Đánh giá cả dấu vết đến nơi lẫn căn cứ lý do; không suy “không nghe máy” thành “khách vắng” hoặc “thiếu log” thành “chắc chắn không đến”.
- [ ] Chứng cứ thay thế và GPS đã được kiểm tra đúng đối tượng, thời gian, chất lượng và thẩm quyền duyệt.
- [ ] Kết luận chờ nêu rõ khoảng trống, người phụ trách, hạn xử lý và điều kiện chuyển cấp; hết hạn không tự coi khách vắng.
- [ ] Chứng cứ đến muộn giữ được bản chốt cũ, lưu căn cứ điều chỉnh và không đảo lần bàn giao vật lý xảy ra sau.
- [ ] Kết quả từng kiện và tổng vận đơn phản ánh giao một phần; không xóa hoặc ghi đè POD đúng của kiện đã giao.
- [ ] COD phải thu, thực thu, thực nộp và chênh lệch có trường riêng; tiền chưa thu không bị ghi thành tiền nhân viên thiếu nộp.
- [ ] Bộ đếm, lịch sử kiện, điều phối và thông báo bên ngoài nhất quán về mức chắc chắn; giữ được bản báo và người duyệt.
- [ ] Quyền truy cập vị trí, liên hệ và chứng từ chỉ giới hạn trong hồ sơ cần kiểm tra; không phát tán toàn bộ hành trình hay thông tin người nhận.

## Ghi nhớ

Điểm cốt lõi của bài là bảo vệ ranh giới giữa **sự kiện được báo**, **chứng cứ đã kiểm tra** và **quyết định được phép thực hiện**. Khi chưa có dấu vết đến điểm giao, quyết định tốt không phải chọn nhanh một lý do khác, mà là giữ đúng trách nhiệm với kiện, ngăn chuyển trạng thái thiếu căn cứ và tổ chức xác minh đủ để xử lý tiếp.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm sự kiện và thời điểm ghi nhận để thiết kế đối chiếu nhật ký theo đối tượng; không dùng riêng chuẩn này để suy ra khách vắng.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra cứu cách chuẩn hóa bước nghiệp vụ, tình trạng và ngữ cảnh sự kiện logistics; đối chiếu khi ánh xạ mã quét/bàn giao với từ điển sự kiện nội bộ, không mặc nhiên coi mã nội bộ của bài là mã chuẩn GS1.
3. [IETF — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu biểu diễn thời gian có múi giờ khi trao đổi và đối soát `occurred_at`, `received_at` giữa thiết bị và trung tâm; định dạng đúng không tự bảo đảm đồng hồ chính xác.

Các nguồn trên hỗ trợ thiết kế và kiểm tra dữ liệu sự kiện. Điều kiện xác minh khách vắng, bộ đếm lượt, thẩm quyền duyệt và hạn xử lý trong bài vẫn là chính sách giả định đã công bố, cần thay bằng chính sách doanh nghiệp được phê duyệt khi áp dụng.
