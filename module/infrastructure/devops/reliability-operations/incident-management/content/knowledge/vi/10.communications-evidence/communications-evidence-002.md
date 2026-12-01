# Ghi dòng thời gian với múi giờ và mốc thời gian nhất quán

Khi một dịch vụ ngừng đáp ứng, đội trực thường thu thập sự kiện từ nhiều nơi: cảnh báo ở hệ thống giám sát, log của ứng dụng, lịch sử triển khai, tin nhắn trong phòng xử lý, cuộc gọi với khách hàng và quyết định của Incident Commander (IC). Mỗi nguồn có thể ghi giờ theo **múi giờ, đồng hồ, độ chính xác và cách hiểu khác nhau**. Nếu ghép những dòng đó mà không chuẩn hóa, nhóm có thể kết luận sai về thứ tự sự kiện, thời điểm bắt đầu ảnh hưởng, hiệu quả giảm thiểu hoặc thời gian khôi phục.

Trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**, quản lý sự cố bao gồm phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp và postmortem không đổ lỗi. **Dòng thời gian sự cố** (*incident timeline*) là bằng chứng kết nối các hoạt động này. Nó cần giúp người đang xử lý thấy điều gì đã xảy ra và thời điểm xảy ra, đồng thời cho phép đội hậu kiểm tái dựng diễn biến từ nguồn gốc đáng tin cậy.

> **Quy tắc cốt lõi:** Trong bản ghi sự cố, dùng một **mốc thời gian chuẩn thống nhất (khuyến nghị UTC)**, lưu nguyên dấu thời gian của nguồn, phân biệt **lúc sự kiện xảy ra** với **lúc biết được** và **lúc ghi chép**, đồng thời ghi rõ độ bất định. Thời gian không chắc chắn phải được ghi là không chắc chắn.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao các mốc có cùng dạng “14:05” có thể chỉ những thời điểm khác nhau.
2. Chuẩn hóa thời gian từ nhiều nguồn sang UTC với dạng ISO 8601/RFC 3339 có múi giờ rõ ràng.
3. Phân biệt thời điểm sự kiện, thời điểm hệ thống ghi nhận, thời điểm con người phát hiện và thời điểm cập nhật tài liệu.
4. Ghi timeline có nguồn gốc, độ tin cậy, người phụ trách và lịch sử đính chính; không tự biến giả thuyết thành dữ kiện.
5. Xử lý tình huống log đến muộn, đồng hồ máy lệch, thay đổi giờ mùa hè (DST), thiếu múi giờ và dữ liệu có độ phân giải khác nhau.
6. Dùng timeline để xác nhận trình tự điều tra, tác động và phục hồi; tính các khoảng thời gian vận hành một cách có điều kiện.
7. Bàn giao dòng thời gian có thể kiểm chứng cho truyền thông và postmortem không đổ lỗi.

## 2. Dòng thời gian có vai trò gì trong quản lý sự cố?

Một timeline không đơn thuần là bảng liệt kê tin nhắn theo thứ tự chat. Nó là **chuỗi các sự kiện, quan sát và quyết định** được ghép từ nhiều nguồn, có phương pháp xác định thời gian rõ ràng.

Ví dụ, dịch vụ thanh toán tăng lỗi sau một lần triển khai. Các thông tin sau được ghi trong hệ thống khác nhau:

| Nguồn | Thời gian hiển thị nguyên gốc | Nội dung |
| --- | --- | --- |
| Log ứng dụng tại Việt Nam | `2026-10-14T14:04:13.250+07:00` | Request checkout đầu tiên trong mẫu bị lỗi |
| Cảnh báo giám sát tại Singapore | `2026-10-14T15:06:00+08:00` | Điều kiện cảnh báo 5xx được kích hoạt |
| Ticket của IC ở New York | `2026-10-14T03:09:00-04:00` | Kích hoạt điều phối sự cố |

Sắp xếp các chuỗi trên theo giờ hiển thị có thể dẫn tới thứ tự sai. Khi chuyển đổi đúng, cả ba cùng nằm trong khoảng **07:04–07:09 UTC** ngày 14/10/2026. Thứ tự thực tế là: xuất hiện lỗi trong log → cảnh báo kích hoạt → IC khai báo sự cố.

Dòng thời gian thống nhất giúp trả lời các câu hỏi khác nhau:

| Giai đoạn | Câu hỏi mà timeline phải hỗ trợ |
| --- | --- |
| Phát hiện | Tín hiệu bất thường đầu tiên xuất hiện khi nào? Hệ thống cảnh báo phát hiện lúc nào? |
| Phân cấp và Incident Command | Ai công bố mức nghiêm trọng, lúc nào, dựa trên thông tin nào? |
| Điều tra | Bằng chứng nào có trước/sau triển khai hoặc thay đổi cấu hình? Giả thuyết được kiểm tra khi nào? |
| Giảm thiểu | Ai duyệt thao tác? Bắt đầu và kết thúc khi nào? Số liệu thay đổi sau đó ra sao? |
| Khôi phục | Dịch vụ đã ổn định từ lúc nào? Kiểm thử người dùng và đối soát tồn đọng hoàn thành khi nào? |
| Truyền thông | Khách hàng hoặc các bên liên quan được thông báo lúc nào; thông tin tại thời điểm đó là gì? |
| Hậu kiểm | Những quyết định được đưa ra với **những dữ kiện đã biết tại thời điểm đó** hay dữ kiện chỉ tìm được sau này? |

Câu cuối đặc biệt quan trọng cho **postmortem không đổ lỗi**: không được đánh giá quyết định trong quá khứ như thể người trực khi đó đã biết tất cả bằng chứng thu thập được sau khi sự cố kết thúc.

## 3. Chọn chuẩn biểu diễn thời gian duy nhất

### 3.1. UTC và ISO 8601/RFC 3339

Với sự cố có nhiều hệ thống hoặc nhiều khu vực, hãy dùng **UTC** làm hệ quy chiếu chung. Một biểu diễn thực dụng là dạng ngày giờ theo ISO 8601, tuân theo cú pháp RFC 3339:

`YYYY-MM-DDTHH:mm:ss[.sss]Z`

Trong đó:

- `T` ngăn ngày và giờ; `Z` thể hiện độ lệch so với UTC bằng 0.
- `+07:00` hay `-04:00` là **độ lệch UTC**, không phải tên vùng giờ.
- Phần giây thập phân chỉ dùng khi dữ liệu nguồn thực sự có độ chính xác tương ứng.
- Giữ ngày đầy đủ ở mỗi dòng để các sự cố qua nửa đêm không bị đảo thứ tự.

Các biểu diễn sau được hiểu rõ:

| Biểu diễn | Ý nghĩa |
| --- | --- |
| `2026-10-14T07:04:13Z` | 07:04:13 UTC |
| `2026-10-14T07:04:13+00:00` | Cùng thời điểm với `07:04:13Z` |
| `2026-10-14T14:04:13+07:00` | 14:04:13 tại vùng có offset +07:00, tương đương 07:04:13 UTC |
| `2026-10-14T15:04:13+08:00` | 15:04:13 tại vùng có offset +08:00, cũng tương đương 07:04:13 UTC |

Trong nhóm phản ứng đang dùng một khu vực hiển thị duy nhất, có thể ghi thêm “14:04 giờ Việt Nam” cho người đọc. **Thời gian chuẩn có offset vẫn là trường chính** trong timeline và nhật ký quyết định.

### 3.2. Quy tắc đổi giờ

Về mặt đại số:

`UTC = giờ địa phương − độ lệch UTC`.

Ví dụ:

- Việt Nam `2026-10-14 14:05:00+07:00` → trừ 7 giờ → `2026-10-14T07:05:00Z`.
- Singapore `2026-10-14 15:05:00+08:00` → trừ 8 giờ → `2026-10-14T07:05:00Z`.
- New York ngày 14/10/2026 dùng `-04:00` → `2026-10-14 03:05:00-04:00` → cộng 4 giờ → `2026-10-14T07:05:00Z`.

**Không tự giả định múi giờ từ tên đội, vị trí văn phòng hoặc địa chỉ IP.** Múi giờ của máy chủ hoặc công cụ hiển thị có thể khác vị trí người vận hành. Nếu nguồn chỉ viết `14:05`, cần xác minh cấu hình timezone hoặc đánh dấu chưa đủ dữ liệu để chuẩn hóa.

### 3.3. Offset khác với vùng giờ có quy tắc DST

Một độ lệch như `-04:00` xác định chính xác một thời điểm đã ghi, nhưng **không đủ để mô tả mọi ngày trong năm** ở một địa điểm có đổi giờ mùa hè. Khi hệ thống cần chuyển đổi thời gian theo địa điểm, dùng tên vùng giờ theo cơ sở dữ liệu IANA, ví dụ:

| Khu vực | IANA timezone | Đặc điểm cần lưu ý |
| --- | --- | --- |
| Việt Nam | `Asia/Ho_Chi_Minh` | UTC+07:00, không đổi DST trong thực hành hiện tại |
| Singapore | `Asia/Singapore` | UTC+08:00, không đổi DST trong thực hành hiện tại |
| New York | `America/New_York` | Có thay đổi giữa UTC−04:00 và UTC−05:00 theo mùa |

Ngày 01/11/2026, New York chuyển từ giờ mùa hè sang giờ tiêu chuẩn, khiến **01:30 xuất hiện hai lần**:

- `2026-11-01T01:30:00-04:00` tương ứng `2026-11-01T05:30:00Z`.
- `2026-11-01T01:30:00-05:00` tương ứng `2026-11-01T06:30:00Z`.

Nếu chỉ lưu “01:30 tại New York”, hai mốc cách nhau một giờ nhưng không thể phân biệt. Vì vậy, lưu **offset hoặc UTC tại thời điểm sự kiện**, và giữ IANA timezone khi cần biết vùng giờ gốc. Tên viết tắt như `CST` có thể mơ hồ giữa nhiều vùng, nên không dùng làm thông tin duy nhất.

## 4. Phân biệt các loại mốc thời gian

Một sự kiện có thể có **nhiều thời gian hợp lệ cùng lúc**. Sự khác nhau nằm ở ý nghĩa của trường dữ liệu.

| Loại mốc | Tên gợi ý | Cách hiểu | Ví dụ |
| --- | --- | --- | --- |
| Thời gian sự kiện thực sự xảy ra | `event_time` | Dịch vụ tạo lỗi, triển khai hoàn thành, thay đổi cấu hình được áp dụng | Request lỗi tại `07:04:13.250Z` |
| Thời gian nguồn ghi nhận | `source_recorded_at` | Agent, logger hoặc monitoring system tạo bản ghi | Log ghi tại `07:04:13.260Z` |
| Thời gian dữ liệu được thu nhận | `ingested_at` | Pipeline trung tâm tiếp nhận sự kiện | Log được tập trung lúc `07:04:18Z` |
| Thời gian con người/hệ thống nhận biết | `detected_at` hoặc `observed_at` | Cảnh báo bắn, kỹ sư thấy triệu chứng, khách hàng báo lỗi | Alert kích hoạt lúc `07:06:00Z` |
| Thời gian tài liệu được cập nhật | `recorded_at` | Scribe nhập sự kiện vào incident record | Scribe nhập lúc `07:08:22Z` |
| Thời gian quyết định | `decision_at` | IC phê duyệt hướng xử lý | Quyết định rollback lúc `07:13:00Z` |
| Thời gian hành động | `started_at` / `completed_at` | Thao tác bắt đầu/kết thúc theo hệ thống chạy việc | Rollback bắt đầu `07:15:00Z`, xong `07:18:00Z` |

Không phải nguồn nào cũng cung cấp đầy đủ các trường. Nếu một dashboard chỉ cho thấy dữ liệu theo bucket mỗi phút, không thể khẳng định sự kiện chính xác đến mili giây chỉ vì xuất dữ liệu ra định dạng có `.000Z`.

**Ví dụ cần giữ hai mốc:** log cho thấy một request lỗi lúc `07:04:13Z`; đội chỉ phát hiện log đó lúc `07:12:00Z`. Bản timeline vẫn xếp sự kiện theo **07:04:13Z**, nhưng ghi `recorded_at=07:12:00Z` và chú thích “phát hiện hồi cứu”. Đó là cách bảo toàn cả thứ tự xảy ra và diễn biến nhận thức của đội.

### 4.1. Mốc kỹ thuật, mốc điều phối và mốc ảnh hưởng không thay thế nhau

| Nhóm | Ví dụ mốc | Vì sao phải tách |
| --- | --- | --- |
| Hệ thống | Deploy bắt đầu, bản mới được phục vụ, request đầu tiên lỗi, cảnh báo kích hoạt | Cho biết hoạt động kỹ thuật đã diễn ra |
| Điều phối | Alert được giao, trực vận hành xác nhận, IC khai báo incident, thay severity, phê duyệt rollback | Cho biết quy trình phản ứng diễn ra |
| Trải nghiệm người dùng | Bắt đầu ảnh hưởng, giảm tác động, hết ảnh hưởng, các giao dịch chậm được xử lý | Cho biết kết quả thực tế đối với người dùng |
| Truyền thông | Thông báo đầu tiên, cập nhật định kỳ, đính chính, thông báo khôi phục | Cho biết các bên liên quan được biết gì và khi nào |

“Rollback hoàn tất lúc 07:18” không đồng nghĩa “người dùng đã khôi phục lúc 07:18”. Ngược lại, “IC tuyên bố RESOLVED lúc 07:36” là mốc điều phối, không tự động là **thời điểm kết thúc ảnh hưởng** nếu chỉ số đã ổn định từ 07:24.

### 4.2. Mốc xảy ra so với mốc được biết

Khi có log được tìm ra sau này, **không viết lại lịch sử như thể đội đã nhìn thấy log từ đầu**. Có thể biểu diễn bằng hai dòng diễn giải:

> `07:04:13Z` — Request checkout đầu tiên trong tập log tra cứu hiện tại bị lỗi (nguồn: E01; tìm thấy sau khi điều tra).  
> `07:12:00Z` — Technical Lead phát hiện dữ liệu E01 trong quá trình rà log, cập nhật giả thuyết; dữ kiện này **chưa được biết** tại thời điểm IC phân loại sự cố lúc 07:09.

Đây là cơ sở để hậu kiểm đánh giá chất lượng tín hiệu, khả năng phát hiện và quyết định phù hợp với thông tin khi đó.

## 5. Thiết kế một dòng timeline có thể kiểm chứng

Một dòng timeline hữu ích tối thiểu phải thể hiện **lúc nào – chuyện gì – dựa trên đâu – tin đến mức nào**.

| Trường | Bắt buộc hay khuyến nghị | Cách ghi |
| --- | --- | --- |
| `event_id` | Khuyến nghị | Mã ổn định `T001`, `T002` để liên kết quyết định/bằng chứng |
| `event_time_utc` | Bắt buộc nếu xác định được | ISO 8601 có `Z`; có thể thay bằng khoảng thời gian khi chưa rõ |
| `source_time_raw` | Khuyến nghị | Giữ chuỗi nguyên bản và múi giờ/offset nguồn, tránh mất khả năng truy vết |
| `recorded_at_utc` | Bắt buộc trong bản ghi tập trung | Scribe ghi vào tài liệu lúc nào |
| `event_type` | Khuyến nghị | `OBSERVATION`, `ALERT`, `ACTION`, `DECISION`, `COMMUNICATION`, `CORRECTION` |
| `description` | Bắt buộc | Một câu nêu sự kiện đo/đã làm, không lồng suy đoán vào dữ kiện |
| `source_ref` | Bắt buộc khi có nguồn | Link log, dashboard, trace, deploy, ticket hoặc người báo cáo |
| `confidence` | Khuyến nghị | `CONFIRMED`, `PROVISIONAL` hoặc `DISPUTED`, có lý do |
| `owner_or_actor` | Theo loại sự kiện | Người thực hiện/IC phê duyệt hoặc hệ thống phát sinh |
| `precision_note` | Khi cần | “Theo bucket 1 phút”, “đồng hồ máy lệch ~90s”, “thời gian ước tính” |

Với quyết định và thao tác quan trọng, nên thêm `decision_id`, `action_id`, kết quả, điều kiện kiểm chứng và liên kết runbook. Không cần nhân bản mọi dashboard vào tài liệu: chỉ cần liên kết đến truy vấn với **bộ lọc, phạm vi thời gian, vùng, đơn vị đo và nhãn phiên bản**. Nếu dashboard có thời hạn lưu dữ liệu ngắn, lưu ảnh chụp/export hợp lệ theo chính sách bằng chứng.

### 5.1. Mẫu timeline dễ đọc trong lúc ứng phó

~~~markdown
## Timeline của INC-20261014-017
Quy ước: toàn bộ Event time và Recorded time dùng UTC.
Đơn vị nhỏ nhất mặc định: giây, trừ khi nguồn có mili giây.
Các dòng được sắp theo Event time, không theo thời điểm nhập.

| ID | Event time (UTC) | Recorded time (UTC) | Loại | Diễn biến | Nguồn | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| T001 | 2026-10-14T07:04:13.250Z | 2026-10-14T07:12:00Z | OBSERVATION | Request checkout lỗi; tìm thấy hồi cứu | E01 | CONFIRMED |
| T002 | 2026-10-14T07:06:00Z | 2026-10-14T07:07:30Z | ALERT | Rule 5xx kích hoạt tại region=sg | E02 | CONFIRMED |
| T003 | 2026-10-14T07:09:00Z | 2026-10-14T07:09:20Z | DECISION | IC khai báo SEV-2 tạm thời | D01 | CONFIRMED |
~~~

Mẫu này cho người đọc thấy **07:04 là thời điểm sự kiện**, dù dữ liệu chỉ được tìm ra lúc 07:12. Có thể tạo bảng “Trạng thái hiện tại” ở trên timeline cho IC và các bên liên quan đọc nhanh, trong khi lịch sử dưới bảng giữ chi tiết.

### 5.2. Mẫu dữ liệu có cấu trúc cho tự động hóa

Khi đội dùng incident bot hoặc export sang hệ thống phân tích, cấu trúc JSON tương đương có thể như sau:

~~~json
{
  "incident_id": "INC-20261014-017",
  "event_id": "T001",
  "event_type": "OBSERVATION",
  "event_time_utc": "2026-10-14T07:04:13.250Z",
  "source_time_raw": "2026-10-14T14:04:13.250+07:00",
  "source_timezone": "Asia/Ho_Chi_Minh",
  "recorded_at_utc": "2026-10-14T07:12:00Z",
  "description": "Request checkout dau tien trong tap log da tra cuu bi loi",
  "source_ref": "E01",
  "confidence": "CONFIRMED",
  "precision_note": "Log goc co do chinh xac mili giay"
}
~~~

Đây là **mẫu minh họa**, không phải schema bắt buộc của một công cụ cụ thể. Độ chính xác mili giây chỉ có ý nghĩa khi nguồn đồng bộ thời gian đủ tốt. Khi log nguồn không có timezone, cần cờ “timezone chưa xác nhận” và không tự tạo chuỗi UTC có vẻ chắc chắn.

## 6. Quy trình thu thập, chuẩn hóa và sắp xếp

### Bước 1: Đánh dấu thời gian và nguồn ngay khi ghi nhận

Trong lúc sự cố đang diễn ra, Scribe hoặc incident bot nên lưu lại thời điểm của lời báo cáo và link nguồn. Nếu kỹ sư nói “deploy xong 3 phút trước”, cần hỏi “theo giờ nào, dựa vào log/job nào?” trước khi tạo một mốc chính xác. Khi chưa rõ, ghi nguyên câu và thời điểm nghe được, rồi thêm nhiệm vụ kiểm tra.

Nên lấy thời gian máy chủ từ API hoặc bản ghi có đồng hồ được quản lý thay vì nhớ thời gian qua cuộc gọi. Tuy nhiên, cũng cần kiểm tra cấu hình timezone và độ lệch đồng hồ của nguồn.

### Bước 2: Lưu nguyên dấu thời gian nguồn

Giữ `source_time_raw` và thông tin hệ thống sinh ra nó; với khoảng dữ liệu cũng giữ bộ lọc và đơn vị:

- Log ứng dụng: thời gian tạo log, vùng, tên service, instance, request/trace ID nếu được phép.
- Alert: lúc điều kiện bắt đầu thỏa, lúc alert engine tạo sự kiện, lúc notification được giao.
- Deploy: lúc job bắt đầu, hoàn tất, thành công/thất bại và phiên bản thực tế được áp dụng.
- Dashboard: khoảng dữ liệu đang nhìn, loại aggregation và kích thước bucket.
- Chat/ticket: thời điểm nền tảng ghi nhận, timezone hiển thị và tác giả.

Không dùng thời điểm **mở dashboard** thay cho thời điểm **metric phát sinh**.

### Bước 3: Chuyển đổi sang UTC bằng dữ liệu múi giờ xác thực

Thứ tự ưu tiên:

1. Dấu thời gian có `Z` hoặc offset rõ ràng → chuyển sang UTC.
2. Dấu thời gian chỉ có giờ địa phương nhưng biết chắc IANA timezone của nguồn **tại thời điểm sự kiện** → chuyển đổi theo quy tắc lịch.
3. Thời gian không đủ offset hoặc vùng giờ, đặc biệt trong giờ DST trùng lặp → ghi `UNVERIFIED_TIMEZONE` và yêu cầu xác minh.
4. Khi đồng hồ nguồn đã được xác định lệch, giữ bản ghi gốc và chú thích độ lệch/sai số; mọi mốc điều chỉnh phải có căn cứ, không tự động sửa ngầm.

Một phép chuyển đổi ngắn bằng Python chuẩn (chỉ là **ví dụ cú pháp**, dùng cho hệ thống chạy Python 3.9+):

~~~python
from datetime import datetime, timezone

source = "2026-10-14T14:04:13.250+07:00"
instant = datetime.fromisoformat(source)
event_time_utc = instant.astimezone(timezone.utc)
print(event_time_utc.isoformat().replace("+00:00", "Z"))
# 2026-10-14T07:04:13.250000Z
~~~

Đoạn mã giữ đúng **thời điểm** vì chuỗi đầu vào đã có offset. Nếu đầu vào là `2026-10-14 14:04` mà thiếu offset, đoạn mã trên không đủ để biết nó là UTC, giờ Việt Nam hay giờ hiển thị của trình duyệt; phải xác định múi giờ trước khi chuyển.

### Bước 4: Gắn loại sự kiện, độ tin cậy và thời điểm ghi nhận

Cùng một mốc thời gian, câu “lỗi tăng sau deploy” là **nhận xét tương quan**, còn “deploy gây lỗi” là **giả thuyết nguyên nhân**. Timeline nên phân loại:

- **OBSERVATION:** metric/log/trace phản ánh một trạng thái đã đo.
- **ALERT:** điều kiện giám sát bị kích hoạt hoặc cảnh báo được giao.
- **ACTION:** thao tác đã thực hiện; có người thực hiện và thời gian.
- **DECISION:** lựa chọn đã được IC hoặc người có thẩm quyền chốt.
- **COMMUNICATION:** thông báo đã được gửi/đính chính, có đối tượng nhận.
- **HYPOTHESIS:** giả thuyết đang kiểm tra; không được trình bày như kết luận.
- **CORRECTION:** đính chính một mốc hoặc mô tả trước đó, kèm căn cứ.

Nếu chưa thể xác nhận, ghi `PROVISIONAL` thay vì bỏ thông tin quan trọng hoặc khẳng định nó là sự thật.

### Bước 5: Sắp theo thời gian xảy ra và ghi rõ trường hợp ngoại lệ

Thông thường, các dòng timeline được sắp theo `event_time_utc` tăng dần. **Không sắp theo thời điểm nhập vào tài liệu hoặc thứ tự tin nhắn đến.** Các sự kiện không xác định được thứ tự vì sai số đồng hồ nên giữ cùng một nhóm “thứ tự chưa xác nhận”, thay vì tự chọn thứ tự chỉ dựa trên một chênh lệch vài giây không đáng tin.

Khi nhận bằng chứng hồi cứu:

- Chèn sự kiện vào vị trí thời gian xảy ra trong timeline.
- Giữ `recorded_at_utc` thực tế của lần thêm.
- Nêu nguồn và ghi chú “bổ sung hồi cứu”.
- Cập nhật nhận định hiện tại nếu bằng chứng thay đổi kết luận.

Một quyết định đã chốt không được sửa thành nội dung chưa từng tồn tại tại thời điểm đó. Có thể thêm dòng đính chính hoặc quyết định thay thế.

### Bước 6: Đồng bộ với điều phối và truyền thông

Sau khi IC thay severity, phê duyệt thao tác hoặc xác nhận khôi phục, Scribe cần ghi lại mốc quyết định và bản thông tin chính thức. Nhóm truyền thông dùng dữ kiện đã được IC xác nhận, nhưng cũng ghi **thời gian phát hành thực tế** của thông báo: thời gian soạn và thời gian gửi có thể khác nhau. Các mốc công khai không được tự suy ra từ timeline nếu chưa có bằng chứng đã gửi.

## 7. Những cạm bẫy thời gian trong hệ thống phân tán

### 7.1. Clock skew: đồng hồ máy lệch

Các node có thể sai lệch thời gian vì cấu hình, NTP/PTP không đồng bộ, máy ảo tạm mất đồng bộ, lỗi hệ thống hoặc đồng hồ bị điều chỉnh. Nếu máy A nhanh hơn máy B 90 giây, log ở A có thể mang timestamp muộn hơn một hành động phụ thuộc nó ở B. Việc sắp xếp chuỗi timestamp khi đó tạo thứ tự giả.

**Ví dụ:** hệ thống triển khai xác nhận hoàn tất lúc `07:18:00Z`, nhưng một log ứng dụng mang timestamp `07:19:20Z` lại được thu thập lúc `07:17:55Z`. Điều này **không nhất thiết chứng tỏ log đi ngược thời gian**; có thể đồng hồ ứng dụng chạy nhanh. Cần kiểm tra dấu thời gian collector, trạng thái đồng bộ thời gian, trace quan hệ nhân quả, sequence ID và hệ thống phát sinh.

Không nên ghi “máy A nhanh chính xác 90 giây” chỉ vì nhìn một log. Khi chưa có chứng cứ, ghi “nghi lệch đồng hồ; thời gian nguồn cần xác minh”. Nếu đã có đo đạc, lưu **thời điểm đo độ lệch, sai số và căn cứ** rồi mới thực hiện chuẩn hóa có chú thích.

### 7.2. Event time khác ingestion time

Hệ thống log có thể gửi theo batch, retry hoặc bị nghẽn mạng; bản ghi phát sinh `07:04` nhưng được trung tâm nhận lúc `07:10`. Từ đó không thể suy rằng sự cố mới bắt đầu lúc `07:10`. Tương tự, metric được gộp theo cửa sổ 1 phút có thể chỉ cho thấy ngưỡng tăng trong khoảng `[07:04, 07:05)`.

Khi một metric ghi “07:05”, cần biết đó là **đầu bucket**, **cuối bucket** hay **mốc lấy mẫu**. Nhiều hệ thống dùng các quy ước khác nhau. Hãy lưu chú giải của truy vấn và tránh phát biểu một thời điểm chính xác hơn độ phân giải nguồn.

### 7.3. Clock wall time và đồng hồ đơn điệu

**Wall-clock time** là ngày giờ có thể chuyển sang UTC và dùng để đối chiếu giữa hệ thống. **Monotonic clock** đo thời gian trôi qua trên cùng một tiến trình hoặc máy, không bị việc điều chỉnh giờ hệ thống ảnh hưởng theo cùng cách. Nếu cần đo một thao tác mất 320 ms, bộ đo duration dựa trên monotonic clock thường phù hợp hơn việc lấy hai timestamp wall-clock rồi trừ, đặc biệt khi clock bị thay đổi.

Tuy nhiên, monotonic clock không tự cung cấp ngày giờ UTC và giá trị đếm của **hai máy khác nhau không so sánh trực tiếp được**. Trong timeline liên hệ nhiều nguồn, dùng UTC đã kiểm soát độ lệch; với latency, dùng duration do instrumentation/trace hỗ trợ và ghi rõ cách đo.

### 7.4. Độ phân giải không bằng độ chính xác

`2026-10-14T07:04:13.250Z` có **độ phân giải** mili giây, nhưng thời gian thực tế có thể bị lệch vài giây nếu đồng hồ nguồn sai. Một biểu đồ theo bucket phút không được đổi thành “07:04:00.000Z chính xác” chỉ bằng thao tác định dạng.

Nếu chỉ biết “ảnh hưởng bắt đầu khoảng 07:04–07:06”, ghi một **khoảng bất định**; nếu có đo độ lệch ±2 giây, ghi rõ sai số đó. Không tự gắn phần mili giây bằng `.000` để tạo cảm giác chính xác giả.

### 7.5. Sự kiện có cùng timestamp và quan hệ nhân quả

Hai sự kiện xảy ra trong cùng giây hoặc cùng bucket không chắc chắn có quan hệ nguyên nhân–kết quả. Trong hệ thống phân tán, trace/span ID, message ID, deployment ID, sequence number hoặc quan hệ gửi–nhận có thể cung cấp thêm thông tin thứ tự. Khi không có bằng chứng đủ chắc chắn, mô tả “cùng khoảng thời gian” chứ không nói sự kiện A đã gây ra B.

### 7.6. Sự cố qua nửa đêm và DST

Nếu bỏ ngày và chỉ ghi `23:58`, `00:03`, việc sắp xếp bằng chữ sẽ sai ngay khi qua nửa đêm. Nếu dùng giờ địa phương ở vùng có DST, một giờ có thể bị lặp hoặc không tồn tại. Timeline phải có **ngày đầy đủ và offset**, sau đó quy về UTC để so sánh.

### 7.7. Chênh lệch định dạng và timestamp epoch

Nhiều API xuất thời gian dạng Unix epoch, có thể là **giây**, **mili giây** hoặc **micro giây** kể từ epoch. Nếu hiểu mili giây thành giây, ngày giờ tạo ra sẽ vô lý. Khi chuẩn hóa, cần xác nhận **đơn vị** qua schema nguồn. Không đoán từ số chữ số nếu có thể xem cấu hình hoặc tài liệu của hệ thống.

## 8. Ví dụ xuyên suốt: sự cố checkout qua ba múi giờ

Tình huống sau **hoàn toàn giả định**. Một API checkout ở vùng Singapore có tỷ lệ lỗi HTTP 5xx tăng. Đội phát triển ở Việt Nam, hệ thống cảnh báo đặt tại Singapore và IC đang làm việc ở New York. Tất cả mốc cuối cùng được chuyển sang UTC.

### 8.1. Thời gian nguồn và thời gian chuẩn hóa

| Mã bằng chứng | Nguồn gốc | Chuỗi giờ gốc | UTC chuẩn hóa | Ý nghĩa |
| --- | --- | --- | --- | --- |
| E01 | Deployment system | `2026-10-14T14:03:00+07:00` | `07:03:00Z` | v4.8.2 được hệ thống deploy xác nhận áp dụng |
| E02 | Checkout application log | `2026-10-14T14:04:13.250+07:00` | `07:04:13.250Z` | Request lỗi đầu tiên trong tập log truy vấn |
| E03 | Monitoring engine | `2026-10-14T15:06:00+08:00` | `07:06:00Z` | Điều kiện cảnh báo 5xx kích hoạt |
| E04 | Notification service | `2026-10-14T15:06:12+08:00` | `07:06:12Z` | Alert được gửi tới người trực |
| E05 | On-call acknowledgement | `2026-10-14T14:07:05+07:00` | `07:07:05Z` | Trực vận hành xác nhận đã nhận alert |
| E06 | Incident record của IC | `2026-10-14T03:09:00-04:00` | `07:09:00Z` | IC khai báo SEV-2 tạm thời |
| E07 | Deployment system | `2026-10-14T14:18:00+07:00` | `07:18:00Z` | Rollback hoàn tất về v4.8.1 |
| E08 | Dashboard + synthetic checks | `2026-10-14T15:24:00+08:00` | `07:24:00Z` | Các chỉ số bắt đầu trở về ngưỡng kiểm chứng |

*Lưu ý:* chữ `07:24:00Z` ở E08 là thời điểm **bắt đầu cửa sổ ổn định theo bằng chứng đã phân tích**, không nhất thiết là thời điểm giao dịch lỗi cuối cùng xảy ra. Cần xem kích thước bucket và độ trễ của metric trước khi ấn định thời điểm hết ảnh hưởng.

### 8.2. Timeline chuẩn để IC và Scribe dùng chung

| Event time (UTC) | Recorded time (UTC) | Loại | Sự kiện hoặc quyết định | Bằng chứng/trách nhiệm |
| --- | --- | --- | --- | --- |
| 07:03:00 | 07:08:30 | ACTION | Hệ thống deploy ghi nhận v4.8.2 được áp dụng | E01; phát hiện hồi cứu |
| 07:04:13.250 | 07:12:00 | OBSERVATION | Request checkout đầu tiên trong tập log đã tra cứu bị lỗi | E02; log xác nhận, tác động toàn phần chưa rõ |
| 07:06:00 | 07:07:15 | ALERT | Điều kiện 5xx của monitoring kích hoạt | E03; đã xác nhận |
| 07:06:12 | 07:07:15 | ALERT | Notification được gửi tới on-call | E04; đã xác nhận |
| 07:07:05 | 07:07:30 | ACTION | On-call xác nhận nhận alert | E05; đã xác nhận |
| 07:09:00 | 07:09:20 | DECISION | IC khai báo `SEV-2` theo chính sách ví dụ; chỉ định Scribe | E06; D01 |
| 07:13:00 | 07:13:20 | DECISION | IC duyệt rollback sau đánh giá rủi ro | D02; ghi giả thuyết, chưa kết luận root cause |
| 07:15:00 | 07:15:20 | ACTION | Gateway Lead bắt đầu rollback v4.8.2 | A01; log job deploy |
| 07:18:00 | 07:18:25 | ACTION | Rollback hoàn tất; bắt đầu quan sát chỉ số, giao dịch và backlog | E07; thao tác hoàn tất, tác động còn đang kiểm tra |
| 07:24:00 | 07:25:00 | OBSERVATION | Mốc bắt đầu một khoảng chỉ số trở về ngưỡng đã định | E08; cần duy trì theo dõi |
| 07:34:00 | 07:34:30 | OBSERVATION | Hoàn thành 10 phút ổn định; synthetic checkout thành công, backlog bình thường | E08/E09; tiêu chí ví dụ được đáp ứng |
| 07:36:00 | 07:36:20 | DECISION | IC xác nhận `RESOLVED` và giao điều tra hậu kiểm | D03; không tuyên bố chắc chắn root cause |

Đọc timeline cho thấy triển khai **có trước** lỗi, nhưng chưa chứng minh nó là nguyên nhân. Rollback bắt đầu lúc 07:15 và xong lúc 07:18, trong khi việc xác nhận ổn định chỉ hoàn tất lúc 07:34. Thao tác kỹ thuật, diễn biến metric và quyết định khôi phục được ghi thành **ba mốc khác nhau**.

### 8.3. Tính các khoảng thời gian một cách đúng nghĩa

Từ các mốc trên, ta có thể minh họa những phép tính khác nhau:

| Chỉ số mô tả | Hai mốc dùng tính | Kết quả minh họa | Giới hạn diễn giải |
| --- | --- | --- | --- |
| Khoảng từ request lỗi đầu tiên **đã quan sát** đến alert kích hoạt | 07:04:13.250 → 07:06:00 | 1 phút 46,75 giây | Không chắc là thời gian phát hiện từ lúc **ảnh hưởng thực sự bắt đầu** |
| Thời gian xác nhận thông báo alert | Alert được gửi 07:06:12 → được acknowledge 07:07:05 | 53 giây | Khác thời gian từ lúc alert engine kích hoạt |
| Thời gian từ alert được acknowledge tới khai báo | 07:07:05 → 07:09:00 | 1 phút 55 giây | Đo nhịp điều phối, không phải thời gian khắc phục |
| Thời gian job rollback | 07:15:00 → 07:18:00 | 3 phút | Không đo thời gian ảnh hưởng người dùng |
| Khoảng từ request lỗi đầu tiên trong mẫu tới khi các chỉ số bắt đầu trở lại ngưỡng | 07:04:13.250 → 07:24:00 | 19 phút 46,75 giây | **Chỉ là ước tính dựa trên bộ bằng chứng hiện có** |
| Khoảng theo dõi ổn định | 07:24:00 → 07:34:00 | 10 phút | Ngưỡng/cửa sổ là giả định để dạy, tùy SLO và runbook |

Trong môi trường thực tế, các chỉ số như MTTD, MTTA hay MTTR có **định nghĩa khác nhau giữa tổ chức**. Cần viết rõ điểm bắt đầu, điểm kết thúc, phạm vi dịch vụ, quy tắc xử lý dữ liệu thiếu và mức độ bất định trước khi tính. Không dùng một con số “MTTR” mà người đọc không thể xác định công thức.

Một công thức mô tả cơ bản:

~~~text
Khoảng thời gian phản ứng theo alert
= Thời điểm acknowledge alert - Thời điểm notification được gửi

Khoảng thời gian job giảm thiểu
= Thời điểm job hoàn tất - Thời điểm job bắt đầu

Khoảng ảnh hưởng người dùng ước tính
= Thời điểm tác động kết thúc ước tính - Thời điểm tác động bắt đầu ước tính
~~~

Mỗi đại lượng cần dựa trên dấu thời gian có cùng hệ quy chiếu; với phép tính khoảng thời gian ngắn bên trong một tiến trình, ưu tiên phép đo duration có clock phù hợp. Không lấy `RESOLVED at` thay cho `impact ended at` nếu hai mốc khác nhau.

### 8.4. Từ timeline đến quyết định và truyền thông

Một trích đoạn decision log phù hợp:

> **D02, 2026-10-14T07:13:00Z** — IC duyệt rollback v4.8.2. Căn cứ: tỷ lệ 5xx tăng và thay đổi triển khai gần thời điểm xảy ra lỗi; đây là hướng giảm thiểu có thể đảo ngược theo đánh giá của Technical Lead. **Nguyên nhân gốc chưa xác nhận.** Người thực hiện: Gateway Lead. Tiêu chí kiểm chứng: phiên bản mục tiêu hoạt động, 5xx và latency về ngưỡng, synthetic checkout thành công và không có tồn đọng bất thường.

Trích đoạn communications log:

> **2026-10-14T07:10:00Z** — Comms Lead phát thông báo nội bộ “Đang điều tra lỗi checkout tại vùng Singapore; mức ảnh hưởng đang xác định; cập nhật tiếp dự kiến 07:20 UTC”. Ghi người duyệt và đường dẫn bản đã phát. Không đổi timestamp thành 07:09 chỉ vì IC đã khai báo lúc đó.

Nếu có thông báo bên ngoài sau rollback, phải ghi mốc **thực sự được gửi**, loại kênh và phạm vi người nhận. Nội dung nên phản ánh kết quả đã xác nhận tại thời điểm phát hành, không gán nguyên nhân dựa trên suy luận về thứ tự sự kiện.

## 9. Khi chưa biết thời gian chính xác: ghi độ bất định

Không phải sự cố nào cũng có log tới từng mili giây. Đội ứng phó nên dùng **khoảng thời gian và mô tả phương pháp suy ra**.

### 9.1. Các cách ghi được khuyến nghị

| Trường hợp | Nên ghi | Không nên ghi |
| --- | --- | --- |
| Bucket metric 1 phút xuất hiện lỗi | “Có lỗi trong cửa sổ `[07:04, 07:05) UTC`, bucket 1 phút” | “Lỗi đầu tiên xảy ra chính xác lúc `07:04:00.000Z`” |
| Khách hàng báo “khoảng 14:00 giờ Việt Nam” | “Khách hàng ước tính khoảng 07:00 UTC; chưa rõ biên sai số, nguồn: ticket K12” | “Ảnh hưởng bắt đầu đúng 07:00 UTC” |
| Log từ node có clock skew chưa xác minh | “Raw time 07:19:20Z; đang kiểm tra offset node; chưa dùng để kết luận thứ tự” | Tự lùi 90 giây mà không lưu căn cứ |
| Alert được chuyển tiếp qua nhiều công cụ | Ghi thời gian `rule_triggered`, `notification_sent`, `acknowledged` riêng | Gộp cả ba thành một trường “alert at” |
| Sự kiện được phát hiện sau khi đã kết thúc | Ghi `event_time` đã đối chiếu và `recorded_at` mới nhất | Ghi nó như một quan sát mà IC đã biết ngay lúc đó |

Ký hiệu khoảng `[07:04, 07:05)` có nghĩa bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc. Nếu nhóm không quen ký hiệu toán học này, dùng lời văn “từ 07:04:00 đến trước 07:05:00 UTC” để tránh hiểu nhầm.

### 9.2. Khi phải sửa một mốc cũ

Giả sử tại 07:20 Scribe nhập “tác động bắt đầu 07:06” vì thấy cảnh báo lúc 07:06. Tới 07:40, log chứng minh request lỗi đã xuất hiện trong cửa sổ 07:04–07:05.

Cách sửa có kiểm soát:

1. Cập nhật trường “impact start (ước tính)” theo bằng chứng mới, ví dụ “không muộn hơn 07:05 theo log E02; thời điểm thực tế sớm hơn chưa xác định”.
2. Thêm dòng `CORRECTION` với thời gian 07:40, nêu rõ nhận định 07:06 dựa trên alert chỉ phản ánh **thời điểm phát hiện**.
3. Giữ link E02, E03 và danh tính người xác minh; sử dụng version history của công cụ.
4. Kiểm tra các bản thông báo và phép tính đã dùng mốc cũ; đính chính khi có tác động tới người đọc.

Không xóa âm thầm cách hiểu trước để biến quá khứ thành một câu chuyện mạch lạc giả tạo.

## 10. Vận hành timeline trong Incident Command

Một timeline hữu ích cần được duy trì cùng nhịp điều phối. Có thể chia trách nhiệm như sau:

| Vai trò | Trách nhiệm về thời gian và dòng sự kiện |
| --- | --- |
| **Incident Commander** | Định nghĩa nhịp cập nhật; xác nhận các mốc điều phối, severity, quyết định giảm thiểu và kết thúc |
| **Scribe** | Ghi timestamp UTC và `recorded_at`, giữ nguyên dấu thời gian nguồn, đánh dấu điều chưa chắc chắn, cập nhật phần tổng quan |
| **Technical Lead** | Xác minh thời gian log, deploy, metric, clock skew và nguồn bằng chứng; giải thích giới hạn của dữ liệu |
| **Action Owner** | Cung cấp thời gian bắt đầu/hoàn tất thao tác cùng kết quả thực tế và link job hoặc dashboard |
| **Communications Lead** | Xác nhận thời gian gửi thông báo, nội dung đã được duyệt và thời điểm đính chính nếu có |

Một nhịp cập nhật tham khảo là sau mọi mốc quan trọng (đổi severity, xác nhận ảnh hưởng mới, quyết định giảm thiểu, hoàn tất hành động, xác nhận phục hồi) và theo lịch ngắn cố định khi sự cố đang diễn ra. Nhịp này **không phải SLA chung**; tổ chức điều chỉnh theo runbook và mức nghiêm trọng.

### 10.1. Kiến trúc thông tin tối giản

~~~mermaid
flowchart TD
    A[Log, trace, metric, alert, deploy] --> B[Giữ raw timestamp, nguồn, độ phân giải]
    C[Ticket, chat, quyết định của IC] --> B
    B --> D{Xác nhận timezone và clock?}
    D -- Có --> E[Chuẩn hóa sang UTC]
    D -- Chưa --> F[Giữ raw time và đánh dấu cần kiểm tra]
    E --> G[Phân loại sự kiện, recorded_at, confidence]
    F --> G
    G --> H[Timeline chuẩn và trạng thái hiện tại]
    H --> I[Điều phối và cập nhật truyền thông]
    H --> J[Bàn giao, kiểm chứng phục hồi, postmortem]
~~~

Mô hình này không yêu cầu dùng một công cụ nhất định. Có thể triển khai bằng ticket, tài liệu hợp tác hoặc nền tảng incident management. Điều quan trọng là **một tài liệu được công nhận là bản chuẩn**, có quyền truy cập phù hợp và link tới dữ liệu gốc.

### 10.2. Bàn giao ca theo mốc thời gian

Trước khi đổi ca, IC/Scribe cần xác nhận:

- “Bản ghi này được cập nhật lần cuối lúc nào?” và ai đã xác minh trạng thái.
- “Những mốc nào đã chắc chắn; mốc nào còn nghi vấn vì timezone/clock skew?”
- “Hành động nào đang chạy; bắt đầu từ lúc nào; lần kiểm tra tiếp theo khi nào?”
- “Cửa sổ tác động dự kiến là gì; mốc hồi phục đã kiểm chứng tới đâu?”
- “Thông báo tiếp theo lúc nào; có kết quả mới cần đính chính không?”

Người nhận ca có thể không đọc toàn bộ kênh chat, nhưng vẫn dựng lại được **sự kiện – hành động – quyết định – kết quả** từ timeline và đường dẫn bằng chứng.

## 11. Bảng lỗi thường gặp và hướng sửa

| Lỗi | Hậu quả điển hình | Cách phòng tránh |
| --- | --- | --- |
| Chỉ ghi `14:05`, không ngày/múi giờ | Sai thứ tự giữa vùng giờ, qua nửa đêm hoặc đổi DST | Ghi ngày đầy đủ, offset và UTC chuẩn |
| Sắp theo thời gian nhập tài liệu | Bằng chứng hồi cứu bị xem là sự kiện mới | Tách `event_time_utc` khỏi `recorded_at_utc` |
| Coi alert fire time là impact start | Đánh giá sai phạm vi/tốc độ phát hiện | Xác minh bằng telemetry, đánh dấu cửa sổ tác động ước tính |
| Coi rollback complete là recovered | Đóng sự cố trước khi người dùng thực sự bình thường | Theo dõi SLI/SLO, synthetic, queue và thời gian ổn định |
| Tin mọi clock hệ thống đều đồng bộ | Kết luận sai về thứ tự và quan hệ nhân quả | Kiểm tra sync, offset, ingestion và trace ID |
| Chuyển timestamp local không có timezone sang UTC bằng suy đoán | Tạo dữ liệu “chính xác” giả | Giữ raw time và cờ chưa xác minh |
| Lưu UTC nhưng xóa thời gian nguồn | Không thể kiểm tra quy trình chuyển đổi | Giữ cả raw timestamp lẫn normalized timestamp |
| Đổi phút thành mili giây bằng thêm `.000` | Thổi phồng độ chính xác | Ghi độ phân giải nguồn và khoảng bất định |
| Tự sửa dòng cũ không để lại dấu vết | Postmortem không biết đội hiểu gì tại từng thời điểm | Thêm correction, nguồn và bản ghi lịch sử |
| Dùng một định nghĩa MTTR mặc định | So sánh sai giữa dịch vụ/đội | Ghi rõ công thức, mốc và loại tác động |
| Sao chép log đầy đủ vào trang chia sẻ rộng | Lộ token, PII hoặc dữ liệu vận hành nhạy cảm | Dẫn link tới kho có phân quyền; loại bỏ dữ liệu nhạy cảm theo chính sách |

## 12. Bài tập thực hành: hợp nhất các sự kiện không cùng múi giờ

Giả sử một nhóm đang dựng timeline cho sự cố API đặt hàng. Các nguồn đưa ra dữ liệu sau; đây là dữ liệu **giả định**:

~~~text
A. App log:        2026-10-14T21:58:30+07:00  - POST /orders trả 503.
B. Alert engine:   2026-10-14T22:00:00+08:00  - Rule lỗi 5xx kích hoạt.
C. Ticket IC:      2026-10-14T10:02:00-04:00  - Khai báo SEV-2.
D. Deploy system:  2026-10-14T14:01:00Z       - Bắt đầu rollback.
E. Scribe note:    2026-10-14T14:06:00Z       - Tìm thấy lại log A.
F. Dashboard:      2026-10-14 14:05 UTC       - Bucket 1 phút về dưới ngưỡng.
G. Chat:           "14:07"                   - "Đã phục hồi", không có timezone.
~~~

**Yêu cầu:**

1. Chuyển A–D về UTC và xếp thứ tự đúng.
2. Với A, đặt `event_time_utc` và `recorded_at_utc` khác nhau khi dùng thông tin từ E.
3. Giải thích vì sao F chưa đủ để công bố thời điểm hồi phục chính xác tới giây.
4. Đối với G, nêu ít nhất hai thông tin cần làm rõ trước khi đưa vào timeline chính thức.
5. Tạo một quyết định mẫu cho IC chỉ xác nhận `MONITORING` sau khi có tiêu chí đo phù hợp; ghi rõ mốc thời gian của chính quyết định.

### 12.1. Đáp án gợi ý và cách tự đánh giá

| Mục | Kết quả mong đợi |
| --- | --- |
| A | `2026-10-14T14:58:30Z`, log ứng dụng |
| B | `2026-10-14T14:00:00Z`, cảnh báo |
| C | `2026-10-14T14:02:00Z`, khai báo |
| D | `2026-10-14T14:01:00Z`, rollback bắt đầu |
| Thứ tự theo timestamp đã cho | B → D → C → A; **thứ tự này đáng ngờ**, vì “log request lỗi” A xuất hiện sau cảnh báo và rollback |
| E | `recorded_at_utc=14:06:00Z` theo lời Scribe; nhưng A có `event_time_utc=14:58:30Z`, **muộn hơn thời điểm E nói đã tìm thấy** |

Dữ liệu bài tập **cố ý có mâu thuẫn**. Không thể chỉ điền bảng rồi tuyên bố lịch sử đã nhất quán: A diễn ra lúc 14:58:30 UTC nhưng được cho là tìm thấy lúc 14:06 UTC cùng ngày, sớm hơn gần một giờ. Trước khi chấp nhận A, cần xác minh giờ log ứng dụng, offset, đồng hồ host, ngày và có nhầm lẫn trong dữ liệu nhập hay không. Không tự “sửa” A thành `13:58:30Z` chỉ để khớp câu chuyện.

Với F, “14:05 UTC” là nhãn bucket một phút, chưa biết đó là thời gian bắt đầu hay kết thúc bucket và chưa chứng minh người dùng đã hết ảnh hưởng. Với G, phải xác minh **ngày/múi giờ của chat** và “phục hồi” được xác nhận dựa trên **tiêu chí, nguồn đo, người có thẩm quyền nào**. Một quyết định `MONITORING` có thể được đề xuất, nhưng chỉ ghi là đã xảy ra sau khi IC xác nhận và có thời điểm thực tế, không tự điền theo suy đoán.

**Mức đạt:** người học nhận ra sự khác biệt giữa **chuẩn hóa đúng cú pháp** và **xác minh sự nhất quán thực tế**. Một timeline sắp xếp được nhưng chứa timestamp mâu thuẫn vẫn chưa đủ đáng tin để dùng kết luận.

## 13. Kiểm tra chất lượng timeline trước khi bàn giao

Dùng các tiêu chí sau trong một cuộc diễn tập, trong ca trực hoặc trước khi chuẩn bị postmortem:

1. **Chuẩn giờ:** tất cả mốc chính có ngày đầy đủ, UTC/offset rõ và nhất quán; timezone gốc được xác minh.
2. **Phân biệt ý nghĩa:** không lẫn `event time`, `detected at`, `recorded at`, `action completed` và `resolved at`.
3. **Có nguồn:** sự kiện quan trọng dẫn tới log, trace, alert, deploy, decision log hoặc người xác nhận có thể truy vấn.
4. **Có độ tin cậy:** mọi mốc ước tính, lệch clock, dữ liệu đến muộn, độ phân giải metric đều được ghi chú.
5. **Không dựng nhân quả giả:** chỉ ra deploy/rollback có trước hoặc sau sự kiện, nhưng không suy ra nguyên nhân gốc khi chưa có kiểm chứng.
6. **Khôi phục có cơ sở:** thời điểm hết ảnh hưởng được tách khỏi hoàn tất thao tác và quyết định đóng sự cố.
7. **Lịch sử có thể truy vết:** bổ sung hồi cứu hoặc đính chính không làm mất những gì đội đã biết vào từng thời điểm.
8. **Dùng được để bàn giao:** người mới có thể trả lời “đã xảy ra gì, lúc nào, dựa vào đâu, còn phải kiểm tra gì và lần cập nhật tiếp theo khi nào”.
9. **An toàn bằng chứng:** URL, log và ảnh chụp tuân theo quyền truy cập, không làm lộ thông tin cá nhân hoặc bí mật.

**Ghi nhớ:** timeline tốt không phải timeline có nhiều chữ số sau dấu thập phân, mà là dòng diễn biến có **mốc thời gian đúng nghĩa, nguồn gốc kiểm tra được và độ bất định được nói rõ**. Khi tất cả vai trò trong Incident Command dùng cùng quy ước UTC, một mốc phát hiện, một quyết định giảm thiểu và một kết quả khôi phục sẽ không bị đánh đồng. Nhờ đó, đội phối hợp nhanh hơn trong sự cố, truyền thông chính xác hơn và có bằng chứng đáng tin cho postmortem không đổ lỗi cũng như cải tiến runbook và diễn tập ứng phó.
