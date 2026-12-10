# Clock skew giữa các thành phần và hành vi phụ thuộc timestamp

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích clock skew, clock drift và khác biệt giữa wall clock với monotonic clock.
- Nhận biết cách timestamp ảnh hưởng đến thứ tự sự kiện, timeout, lease, TTL, token, chứng thư và đối soát dữ liệu.
- Thiết kế phép kiểm tra khi đồng hồ giữa client, service, database, broker và node lệch nhau.
- Phân biệt lỗi do đồng hồ hệ thống với độ trễ mạng, xử lý bất đồng bộ và thứ tự commit.
- Xác định giới hạn sai lệch thời gian chấp nhận được và bằng chứng cần thu thập trong kiểm thử reliability.
- Xác minh hệ thống vẫn giữ bất biến nghiệp vụ khi timestamp đến sớm, đến muộn hoặc không đơn điệu.

## 1. Clock skew là gì và vì sao ảnh hưởng đến độ tin cậy

Mỗi máy hoặc thành phần có thể đọc thời gian từ đồng hồ hệ thống riêng. Dù các máy cùng sử dụng NTP hoặc một nguồn đồng bộ, thời gian chúng quan sát được vẫn có thể lệch nhau do độ trễ mạng, cấu hình đồng bộ, tải hệ thống, suspend/resume, sai lệch phần cứng hoặc điều chỉnh đồng hồ.

**Clock skew** là độ chênh giữa thời gian được hai đồng hồ báo tại cùng một thời điểm thực. **Clock drift** là tốc độ một đồng hồ chạy nhanh hoặc chậm dần so với nguồn tham chiếu. Skew mô tả sai lệch tại một thời điểm; drift mô tả sai lệch tích lũy theo thời gian.

Trong một hệ thống phân tán, timestamp thường được dùng để:

- Ghi thời điểm tạo, cập nhật hoặc xác nhận giao dịch.
- Sắp xếp event và xác định bản ghi mới nhất.
- Tính timeout, deadline, lease và TTL.
- Kiểm tra hạn sử dụng của token, certificate hoặc credential.
- Chọn dữ liệu cần backup, replay hoặc khôi phục theo một thời điểm.
- Ghép log và trace từ nhiều service để điều tra sự cố.

Nếu đồng hồ giữa các thành phần lệch nhau, những quyết định dựa trên timestamp có thể sai dù từng thành phần vẫn hoạt động bình thường. Ví dụ, service A ghi một event lúc 10:00:05 theo đồng hồ của nó; service B thực tế nhận event sau đó nhưng đồng hồ B chậm 8 giây nên ghi nhận 09:59:57. Một truy vấn chọn “event mới nhất” theo timestamp có thể chọn sai bản ghi.

Clock skew không tự động làm mọi thứ sai. Tác động phụ thuộc vào cách hệ thống sử dụng thời gian, độ lớn sai lệch, độ trễ mạng, giới hạn nghiệp vụ và nguồn timestamp được tin cậy. Kiểm thử cần xác định chính xác quyết định nào phụ thuộc thời gian và bất biến nào phải được giữ.

## 2. Wall clock và monotonic clock

### 2.1 Wall clock

Wall clock là thời gian lịch mà con người đọc được, thường biểu diễn theo UTC hoặc múi giờ địa phương. Ví dụ `2026-12-10T03:00:00Z`. Nó phù hợp để lưu thời điểm sự kiện, hiển thị cho người dùng và đối chiếu với hệ thống bên ngoài.

Wall clock có thể được điều chỉnh. NTP daemon có thể slew (điều chỉnh tốc độ đồng hồ trong một khoảng thời gian) hoặc step (nhảy thời gian) tùy cấu hình và mức sai lệch. Người vận hành cũng có thể thay đổi giờ hệ thống; máy ảo có thể bị ảnh hưởng khi host suspend/resume hoặc đồng hồ ảo được đồng bộ lại.

Vì wall clock có thể nhảy tiến hoặc lùi, không nên dùng phép trừ hai lần đọc wall clock để đo thời lượng chính xác hoặc làm bộ đếm timeout trong cùng một process.

### 2.2 Monotonic clock

Monotonic clock là đồng hồ chỉ dùng để đo thời gian trôi qua; giá trị của nó không được thiết kế để biểu diễn ngày giờ lịch và không nên lùi trong quá trình chạy. Runtime và hệ điều hành cung cấp API monotonic để đo duration, timeout và deadline.

Ví dụ khái niệm:

```python
import time

started = time.monotonic()
perform_operation()
elapsed_seconds = time.monotonic() - started

event_time_utc = time.time()
```

`time.monotonic()` phù hợp để đo thời lượng trong process; `time.time()` thường trả wall clock dạng epoch và phù hợp khi cần lưu timestamp lịch. Tên API cụ thể phụ thuộc ngôn ngữ và runtime.

### 2.3 Chọn đúng loại đồng hồ

| Nhu cầu | Loại thời gian nên dùng | Lý do |
| --- | --- | --- |
| Ghi timestamp nghiệp vụ hoặc audit | Wall clock UTC | Có thể đối chiếu giữa hệ thống và người vận hành. |
| Đo thời gian xử lý trong một process | Monotonic clock | Không bị ảnh hưởng bởi wall clock nhảy tiến/lùi. |
| Timeout hoặc deadline nội bộ | Monotonic clock hoặc API deadline của runtime | Thời hạn không bị kéo dài hoặc kết thúc sớm do chỉnh giờ. |
| Sắp thứ tự giao dịch trong database | Commit sequence, LSN hoặc sequence có semantics rõ; timestamp chỉ là thuộc tính bổ trợ | Timestamp của nhiều máy không đảm bảo thứ tự nhân quả. |
| Hiển thị thời điểm cho người dùng | Wall clock có timezone rõ | Phù hợp với ngữ cảnh lịch. |
| Đối chiếu log nhiều máy | UTC timestamp kèm host/instance và thông tin đồng bộ thời gian | Giảm nhầm lẫn múi giờ và hỗ trợ phân tích sai lệch. |

Một deadline có thể được truyền giữa các service dưới dạng thời lượng còn lại hoặc deadline theo giao thức. Nếu truyền wall-clock deadline tuyệt đối, cần tính đến skew giữa máy gửi và máy nhận. Một số RPC framework có cơ chế truyền timeout budget để tránh phụ thuộc trực tiếp vào đồng hồ lịch của hai máy.

## 3. Nguồn gốc của skew và drift

Các nguyên nhân phổ biến gồm:

- NTP chưa được cấu hình, không truy cập được nguồn thời gian hoặc daemon đồng bộ bị dừng.
- Mỗi node dùng nguồn NTP khác nhau có chất lượng hoặc độ trễ khác nhau.
- Máy ảo hoặc container host có thời gian bị điều chỉnh; container thường dùng clock của kernel host nên không có đồng hồ lịch độc lập.
- Máy suspend/resume, snapshot/restore VM hoặc thay đổi trạng thái hypervisor làm clock nhảy.
- Tải CPU cao hoặc vấn đề phần cứng khiến clock source hoạt động không như mong đợi.
- Cấu hình timezone khác nhau làm log hiển thị lệch giờ dù epoch thực tế tương đương.
- Ứng dụng dùng timestamp do client gửi mà không kiểm tra nguồn và độ tin cậy.

### 3.1 NTP và nguồn đồng bộ thời gian

NTP (Network Time Protocol) đồng bộ đồng hồ qua mạng. Dịch vụ NTP ước lượng offset và độ trễ tới nguồn thời gian, sau đó điều chỉnh đồng hồ theo chính sách. NTP không đảm bảo tất cả máy có cùng thời gian tuyệt đối; độ chính xác phụ thuộc mạng, nguồn tham chiếu, cấu hình và trạng thái client.

Trong Linux, có thể kiểm tra trạng thái bằng công cụ phù hợp với hệ thống, chẳng hạn:

```bash
timedatectl status
chronyc tracking
chronyc sources -v
```

Không phải máy nào cũng cài `chrony`; có hệ thống dùng `systemd-timesyncd`, `ntpd` hoặc dịch vụ quản lý thời gian của nền tảng. Hãy dùng công cụ đang được cấu hình chính thức và lưu lại offset, trạng thái sync, nguồn thời gian và thời điểm kiểm tra.

### 3.2 UTC và timezone

Timezone khác nhau không nhất thiết là clock skew. Hai máy có thể hiển thị giờ khác nhau nhưng cùng một thời điểm UTC. Ngược lại, hai máy cùng hiển thị `10:00` vẫn có thể lệch thật nếu đồng hồ của chúng sai.

Nên lưu timestamp kỹ thuật ở UTC, dùng định dạng có timezone hoặc epoch theo hợp đồng. Chuyển sang timezone địa phương ở lớp hiển thị. Tránh lưu timestamp không có timezone vì không thể biết nó biểu diễn UTC hay giờ địa phương.

## 4. Timestamp có thể làm sai thứ tự sự kiện

### 4.1 Thời gian ghi nhận không phải lúc nào cũng là thứ tự nhân quả

Giả sử service A phát event E1 trước E2. E1 đi qua mạng chậm hơn E2 và đồng hồ của consumer C lệch so với producer. Timestamp ghi ở các thành phần có thể cho thấy E2 “cũ” hơn E1 dù E2 được xử lý sau.

Cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nguồn phát.
- **Ingest/receive time:** thời điểm hệ thống nhận sự kiện.
- **Processing time:** thời điểm worker xử lý sự kiện.
- **Commit time:** thời điểm kết quả được ghi bền vững.
- **Sequence/offset:** vị trí có thứ tự trong một log, partition hoặc transaction stream.

Các thời điểm này trả lời câu hỏi khác nhau. Nếu cần thứ tự trong cùng một partition, offset hoặc sequence thường đáng tin hơn timestamp. Nếu cần thời gian nghiệp vụ từ thiết bị ngoài, event time có ý nghĩa nhưng phải kèm thông tin chất lượng đồng hồ và quy tắc xử lý dữ liệu đến muộn.

### 4.2 “Last write wins” và dữ liệu bị ghi đè

Một số hệ thống chọn bản cập nhật có timestamp lớn nhất. Nếu client hoặc replica có clock nhanh hơn, một giá trị cũ có thể được coi là mới và ghi đè dữ liệu đúng. Ví dụ:

| Bản cập nhật | Thời điểm thực tế | Timestamp do máy ghi tạo |
| --- | --- | --- |
| A: địa chỉ mới | 10:00:00 | 10:00:02 (clock đúng gần đúng) |
| B: địa chỉ cũ từ replica lệch giờ | 09:59:58 | 10:00:10 (clock nhanh 12 giây) |

Nếu dùng timestamp đơn thuần để chọn bản ghi mới nhất, B có thể thắng A dù nó phản ánh trạng thái cũ. Cách khắc phục tùy kiến trúc: dùng version tăng đơn điệu, optimistic concurrency, transaction sequence, causal metadata hoặc quy tắc merge nghiệp vụ thay vì tin tuyệt đối vào timestamp từ client.

### 4.3 Event đến muộn và cửa sổ xử lý

Stream processor có thể dùng watermark để quyết định khi nào một cửa sổ event time được xem là đủ dữ liệu. Nếu clock skew hoặc event đến muộn vượt giới hạn lateness, event có thể bị loại, đưa vào late-event path hoặc làm kết quả cửa sổ thay đổi sau khi đã phát hành.

Kiểm thử nên thay đổi cả event time và arrival time để xác minh:

- Event có timestamp trong tương lai bị xử lý thế nào?
- Event cũ đến sau watermark có bị bỏ hoặc xử lý bù không?
- Dữ liệu đến trùng hoặc sai thứ tự có làm double count không?
- Kết quả đã phát hành có được cập nhật theo chính sách late data không?

## 5. Hành vi phụ thuộc timestamp ngoài thứ tự sự kiện

Clock skew có thể tác động tới nhiều cơ chế vận hành và bảo mật:

| Cơ chế | Phụ thuộc thời gian | Hành vi có thể sai khi skew |
| --- | --- | --- |
| Timeout/deadline | So sánh thời điểm hiện tại với deadline | Request bị timeout quá sớm hoặc chờ lâu hơn ngân sách. |
| Lease/distributed lock | Thời hạn sở hữu tài nguyên | Hai worker cùng nghĩ lease còn hiệu lực hoặc worker hợp lệ bị coi là hết hạn. |
| TTL/cache expiration | Thời điểm hết hạn của entry | Dữ liệu bị xóa sớm hoặc tồn tại lâu hơn chính sách. |
| JWT/token | `iat`, `nbf`, `exp` | Token hợp lệ bị từ chối hoặc token hết hạn vẫn được chấp nhận trong một khoảng không mong muốn. |
| TLS certificate | `NotBefore`, `NotAfter` | Handshake thất bại do máy nhận nghĩ certificate chưa có hiệu lực hoặc đã hết hạn. |
| Backup/PITR | Timestamp và log position | Chọn sai điểm khôi phục hoặc bỏ sót dữ liệu quanh mốc sự cố. |
| Audit/log correlation | Timestamp ghi ở nhiều máy | Dựng sai thứ tự sự kiện khi điều tra. |
| Scheduler/cron | Giờ lịch và timezone | Job chạy trùng, bỏ lỡ hoặc chạy lệch giờ khi đồng hồ thay đổi. |

### 5.1 Lease và distributed lock

Nếu lease được xác định bằng `expires_at` theo wall clock, một máy có đồng hồ chạy nhanh có thể kết luận lease đã hết hạn trong khi chủ sở hữu cũ vẫn đang làm việc. Một máy có đồng hồ chậm có thể tiếp tục tin lease còn hiệu lực sau khi hệ thống khác đã cấp lease mới.

Để bảo vệ dữ liệu, lease thường cần thêm fencing token hoặc generation tăng đơn điệu. Mỗi lần cấp quyền mới, token tăng; storage hoặc resource đích từ chối thao tác từ owner có token cũ. Nhờ vậy, chỉ dựa vào thời gian không phải cơ chế duy nhất ngăn hai owner cùng ghi.

### 5.2 Token và certificate

JWT thường có `iat`, `nbf` và `exp`. Hệ thống có thể cho phép một khoảng clock tolerance nhỏ để bù sai lệch, nhưng khoảng này cần giới hạn và thống nhất. Tolerance quá lớn làm tăng thời gian token có thể được chấp nhận ngoài thời hạn mong muốn.

Certificate TLS cũng phụ thuộc đồng hồ để xác định hiệu lực. Khi triển khai certificate mới, node lệch giờ có thể báo lỗi `not yet valid` hoặc `expired`. Hãy kiểm tra cả thời gian hệ thống, chain, SAN và thời hạn certificate trước khi kết luận lỗi mạng.

## 6. Thiết kế kiểm thử clock skew có kiểm soát

### 6.1 Xác định mục tiêu và giới hạn

Trước khi thử nghiệm, lập danh sách thành phần có timestamp tương tác: client, API gateway, service, database, broker, worker, cache, node và hệ thống bên ngoài. Xác định nguồn thời gian, loại clock được dùng và hành vi mong đợi khi skew xuất hiện.

Chọn độ lệch theo từng nấc, ví dụ 100 ms, 500 ms, 2 giây hoặc một mức lớn hơn nếu có giả thuyết cụ thể. Đây chỉ là ví dụ; mức thử nghiệm phải dựa trên sai lệch có thể gặp, tolerance của giao thức và blast radius chấp nhận được.

Không thay đổi đồng hồ của host production hoặc node dùng chung để thử nghiệm. Ưu tiên clock abstraction trong test harness, time offset ở container/VM cô lập, fake clock trong ứng dụng hoặc mô phỏng timestamp ở biên request. Nếu cần thử ở cấp hệ điều hành, dùng node thử nghiệm riêng có thể rollback.

### 6.2 Các kịch bản cần kiểm tra

| Kịch bản | Cách tạo điều kiện | Kết quả cần xác minh |
| --- | --- | --- |
| Một service chạy nhanh hơn | Cấp clock offset dương cho service thử nghiệm hoặc gửi timestamp tương lai qua test harness. | Không ghi đè dữ liệu mới bằng dữ liệu cũ; token/lease xử lý theo tolerance đã định. |
| Một service chạy chậm hơn | Cấp clock offset âm cho một consumer hoặc replica. | Event không bị coi là mới sai; TTL/lease không kéo dài ngoài giới hạn. |
| Clock nhảy tiến | Mô phỏng wall clock step forward. | Timeout/lease không kết thúc hàng loạt ngoài dự kiến; duration nội bộ dùng monotonic clock. |
| Clock nhảy lùi | Mô phỏng wall clock step backward. | Timeout không bị kéo dài; thứ tự event không dựa vào wall clock đơn thuần. |
| Drift tăng dần | Tăng offset theo thời gian. | Cảnh báo phát hiện drift; hành vi vẫn nằm trong giới hạn hoặc fail-safe. |
| Event đến muộn | Gửi event time cũ với arrival time hiện tại. | Watermark, late-event handling và reconciliation đúng chính sách. |
| Token/certificate sát hạn | Tạo thời gian hiệu lực gần hiện tại trong môi trường test. | Clock tolerance, refresh và xác thực hoạt động đúng. |
| Nhiều node lệch khác nhau | Gán offset khác nhau cho producer, consumer và database test. | Hệ thống không suy luận thứ tự nhân quả chỉ từ timestamp. |

### 6.3 Đo skew thực tế

Không chỉ ghi offset đã cấu hình. Thu thập:

- Offset hiện tại so với nguồn tham chiếu trên từng node.
- Nguồn NTP/PTP, trạng thái synchronized và độ ổn định của nguồn.
- Wall clock và monotonic duration tại các mốc xử lý.
- Event time, receive time, processing time và commit time.
- Sequence/offset hoặc transaction log position.
- Tỷ lệ event đến muộn, timestamp tương lai và bản ghi bị từ chối.
- Lỗi timeout, lease expiry, token validation và certificate handshake.

Nếu có thể, ghi timestamp từ cả producer và consumer cùng correlation ID. Sai khác giữa chúng là tín hiệu để điều tra, nhưng cần tính cả network transit và thời gian xử lý; không thể coi toàn bộ chênh lệch là clock skew.

## 7. Ví dụ: hai service sắp xếp cập nhật theo timestamp

Giả sử service Profile nhận cập nhật địa chỉ từ hai thiết bị. Mỗi thiết bị gửi `updated_at`; backend dùng timestamp để chọn giá trị mới nhất.

Thiết bị A có đồng hồ đúng và gửi địa chỉ mới lúc 10:00:00 với timestamp 10:00:00. Thiết bị B đang chậm dữ liệu nhưng clock nhanh 15 giây, gửi giá trị cũ lúc 09:59:55 với timestamp 10:00:10. Quy tắc last-write-wins dựa trên timestamp sẽ chọn dữ liệu B.

Một phép kiểm thử nên:

1. Tạo hai bản cập nhật có thứ tự nghiệp vụ đã biết.
2. Đặt clock offset khác nhau cho hai producer hoặc giả lập timestamp tại API boundary.
3. Gửi dữ liệu theo cả thứ tự đến bình thường và đảo thứ tự.
4. Quan sát timestamp được lưu, version, conflict resolution và kết quả cuối.
5. Xác minh backend có dùng version/sequence hoặc quy tắc nghiệp vụ để tránh dữ liệu cũ ghi đè dữ liệu mới.
6. Kiểm tra log và metric ghi nhận timestamp tương lai hoặc skew vượt tolerance.

Nếu hợp đồng yêu cầu client timestamp là nguồn có thẩm quyền, hệ thống cần giới hạn độ lệch chấp nhận được và có quy trình xử lý timestamp bất thường. Nếu backend là nguồn có thẩm quyền, nên tạo server-side commit time hoặc version tăng đơn điệu, đồng thời giữ client event time như metadata.

## 8. Xử lý timeout, deadline và duration an toàn

Timeout trong process nên dựa trên monotonic clock hoặc cơ chế deadline của runtime. Một mẫu logic khái niệm:

```text
deadline = monotonic_now() + timeout_budget

while work_not_finished:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        stop_waiting()
    wait_for_next_step(timeout=remaining)
```

Khi truyền deadline qua nhiều service, nên truyền timeout budget còn lại hoặc dùng giao thức đã định nghĩa semantics deadline. Nếu mỗi service tự cộng timeout mới, tổng thời gian end-to-end có thể vượt ngân sách. Nếu truyền absolute wall-clock deadline giữa các máy, cần tính clock skew và tránh để sai lệch làm request bị từ chối quá sớm.

Không dùng timestamp client để quyết định thời gian chờ nội bộ nếu client có thể gửi giá trị tùy ý. Server nên kiểm soát deadline tối đa, kiểm tra giá trị âm/quá xa trong tương lai và áp dụng giới hạn theo SLO.

## 9. Quan sát, cảnh báo và bằng chứng

Để vận hành đáng tin cậy, nên có metric hoặc log về:

- NTP/PTP synchronization state và clock offset theo node.
- Clock step, slew, leap second handling nếu liên quan và sự kiện suspend/resume.
- Timestamp nằm ngoài khoảng hợp lý so với server time.
- Số event đến muộn, event tương lai và event bị loại do watermark.
- Lease renewal failure, fencing token rejection và lock contention.
- Token not-yet-valid/expired và TLS certificate validity errors.
- Timeout theo client, service và dependency; phân biệt queue wait, processing time và network time.

Khi điều tra, chuẩn hóa log về UTC và giữ thông tin host/instance. Không sắp xếp toàn bộ log theo timestamp rồi kết luận đó là thứ tự thực thi. Hãy dùng trace parent-child, correlation ID, sequence, broker offset và commit record để tái dựng quan hệ nhân quả.

Một báo cáo thử nghiệm nên ghi clock offset theo từng thành phần, loại clock được tác động, thời gian bắt đầu/kết thúc, mức drift, workload, các metric trước/trong/sau và bất biến đã kiểm tra. Nếu không đo được skew thực tế, kết quả chỉ chứng minh hành vi với offset cấu hình trong test harness.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng wall clock để đo duration | Đồng hồ nhảy có thể tạo duration âm hoặc sai. | Dùng monotonic clock cho timeout và elapsed time. |
| Dùng timestamp để suy ra thứ tự nhân quả | Clock skew và network delay làm thứ tự sai. | Dùng sequence, offset, commit position hoặc causal metadata. |
| Chỉ lưu giờ địa phương không timezone | Log không thể ghép chính xác giữa môi trường. | Lưu UTC hoặc timestamp có offset rõ. |
| Tin timestamp client tuyệt đối | Client sai giờ hoặc độc hại có thể ghi đè dữ liệu mới. | Validate skew, dùng server-side version/sequence và quy tắc conflict. |
| Tăng clock tolerance quá lớn | Token hoặc certificate có thể được chấp nhận ngoài khoảng mong muốn. | Đặt tolerance nhỏ theo SLA và theo dõi skew thực tế. |
| Chỉ kiểm tra NTP báo synchronized | Một node vẫn có thể có offset hoặc drift vượt giới hạn nghiệp vụ. | Theo dõi offset, nguồn, độ ổn định và hành vi ứng dụng. |
| Thay giờ host dùng chung để test | Có thể ảnh hưởng scheduler, certificate, lease và dịch vụ khác. | Dùng fake clock, test harness hoặc môi trường cô lập. |
| Không phân biệt event time với receive time | Event đến muộn bị hiểu nhầm là dữ liệu mới hoặc lỗi mạng. | Ghi riêng các mốc và định nghĩa watermark/lateness. |

## 11. Checklist trước khi chấp nhận kết quả

- [ ] Đã xác định thành phần nào tạo, truyền, lưu và tiêu thụ timestamp.
- [ ] Đã phân biệt wall clock, monotonic clock, event time, receive time và commit time.
- [ ] Timestamp kỹ thuật có UTC/timezone và nguồn thời gian rõ ràng.
- [ ] Timeout/deadline nội bộ dùng monotonic clock hoặc cơ chế runtime phù hợp.
- [ ] Nguồn đồng bộ, clock offset và drift được đo trên các node liên quan.
- [ ] Đã thử clock skew dương, âm, step và drift trong môi trường cô lập.
- [ ] Đã kiểm tra thứ tự event, last-write-wins, watermark và dữ liệu đến muộn.
- [ ] Lease/lock có fencing hoặc cơ chế bảo vệ khỏi owner cũ.
- [ ] Token, certificate và TTL hoạt động đúng với clock tolerance đã định.
- [ ] Log/trace có correlation ID và không dùng timestamp đơn thuần làm thứ tự nhân quả.
- [ ] SLI/SLO, bất biến nghiệp vụ và bằng chứng phục hồi không bị vi phạm khi skew nằm trong phạm vi thử nghiệm.

## Kết luận

Clock skew có thể làm sai quyết định dựa trên timestamp như sắp xếp event, hết hạn lease, timeout, TTL, token và khôi phục theo thời điểm. Hệ thống nên dùng wall clock UTC để ghi thời điểm lịch, monotonic clock để đo duration, và sequence/offset hoặc fencing token khi cần thứ tự hay quyền sở hữu có thể kiểm chứng. Kiểm thử clock skew có kiểm soát cần đo offset thực tế, tạo cả timestamp sớm và muộn, xác minh bất biến dữ liệu và quan sát hành vi trước, trong và sau khi đồng hồ được đồng bộ lại.
