# Phân biệt dữ liệu chưa phát sinh, đang trễ và bị lỗi thu thập

Một biểu đồ trống hoặc kết quả tìm kiếm bằng không chỉ cho biết bạn chưa quan sát được dữ liệu trong phạm vi đang xem. Nó chưa đủ để kết luận ứng dụng không có hoạt động, Agent hỏng hay Datadog xử lý chậm.

Trong lần thu thập đầu tiên, cần phân biệt ba tình huống: **nguồn chưa tạo dữ liệu**, **dữ liệu đã tạo nhưng chưa tới điểm quan sát**, và **một chặng thu thập hoặc chuyển tiếp gặp lỗi**. Ngoài ra, dữ liệu có thể đã đến nhưng bị bỏ ngoài kết quả do bộ lọc, quyền, thời gian hoặc chính sách dữ liệu.

Bài học xây dựng cách kiểm tra theo bằng chứng. Phương pháp áp dụng cho metrics, logs và APM traces, giúp bạn sửa đúng chặng, tránh tạo tải thử quá mức và không biến khoảng trống dữ liệu thành kết luận sai về hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt không có sự kiện, dữ liệu đến muộn và lỗi pipeline.
- Tách dữ liệu bằng 0 khỏi không có mẫu dữ liệu.
- Đọc thời gian phát sinh, thu thập và xuất hiện để điều tra độ trễ.
- Thiết kế một phép thử nhỏ có dấu mốc nhận diện.
- Xác định ranh giới giữa chặng đã có bằng chứng và chặng chưa có bằng chứng.
- Nhận diện dữ liệu bị lọc, sampling, hết thời gian lưu hoặc tìm sai phạm vi.
- Đưa ra kết luận có mức chắc chắn phù hợp.

Bạn nên biết đường dữ liệu cơ bản: nguồn phát, thành phần thu thập, chuyển tiếp, Datadog và truy vấn của người dùng. Không cần tạo tải lớn hoặc thay cấu hình production để học bài.

## 2. Ba trạng thái và bằng chứng cần có

| Trạng thái đang xem xét | Ý nghĩa | Bằng chứng ủng hộ | Điều chưa đủ để kết luận |
| --- | --- | --- | --- |
| Chưa phát sinh | Điều kiện tạo telemetry chưa xảy ra hoặc nguồn chưa chạy đến điểm phát dữ liệu | Lịch công việc chưa đến, nhánh xử lý chưa được gọi, nguồn xác nhận không có sự kiện tương ứng | Một biểu đồ trống |
| Đang trễ | Dữ liệu đã được tạo và chưa xuất hiện ở điểm quan sát đúng thời điểm mong đợi | Có bản ghi tại nguồn, hàng đợi hoặc đệm có dữ liệu, sau đó quan sát được dữ liệu đến muộn | Một lần retry trong quá khứ |
| Có lỗi thu thập hoặc chuyển tiếp | Một chặng không thực hiện được công việc dự kiến | Lỗi đọc nguồn, lỗi xác thực, kết nối bị từ chối, dữ liệu bị loại do lỗi xử lý | Tiến trình vẫn còn chạy hoặc một luồng khác vẫn có dữ liệu |

Các trạng thái có thể liên quan nhau. Một lỗi mạng có thể tạo backlog, khiến dữ liệu đến muộn sau khi kết nối phục hồi. Nếu vượt giới hạn đệm, một phần dữ liệu có thể mất và không bao giờ đến.

Vì vậy, đừng ép mọi trường hợp vào một nhãn duy nhất quá sớm. Có thể cần ghi nhận “đã có lỗi chuyển tiếp, đang chờ xác nhận phần dữ liệu nào được gửi bù”.

### Một nhóm nguyên nhân cần kiểm tra riêng

Dữ liệu có thể đã tới nhưng không thuộc tập bạn đang nhìn:

- Sai organization hoặc site.
- Lọc sai `env`, `service`, `version` hoặc nguồn.
- Khoảng thời gian không bao phủ thời điểm sự kiện.
- Người dùng thiếu quyền xem dữ liệu liên quan.
- Sampling, bộ lọc hoặc chính sách giữ dữ liệu không giữ sự kiện đó.
- Dữ liệu đã hết phạm vi lưu giữ hoặc khả năng truy vấn tương ứng.

Đây không nhất thiết là lỗi thu thập. Tách nhóm này giúp tránh sửa một pipeline đang hoạt động đúng thiết kế.

## 3. Không có mẫu dữ liệu khác giá trị bằng 0

Giả sử bạn theo dõi số công việc hoàn tất của một worker.

```text
Trường hợp A:
Nguồn gửi một mẫu xác nhận số công việc trong khoảng là 0.

Trường hợp B:
Không nhận được mẫu nào trong khoảng.
```

Ở A, có dữ liệu về trạng thái không phát sinh công việc theo cách đo đã thiết kế. Ở B, chưa biết worker không có việc, worker dừng, đường thu thập lỗi hay nguồn chỉ phát dữ liệu khi có sự kiện.

### Nguồn định kỳ và nguồn theo sự kiện

| Kiểu nguồn | Ví dụ | Kỳ vọng về khoảng trống |
| --- | --- | --- |
| Gửi định kỳ | Một phép đo tài nguyên hoặc heartbeat theo chu kỳ | Khoảng trống vượt mức dự kiến có thể là dấu hiệu cần điều tra |
| Gửi khi có sự kiện | Log lỗi hoặc sự kiện hoàn tất đơn hàng | Không có bản ghi có thể hoàn toàn bình thường khi không có sự kiện |
| Chạy theo lịch | Job ban đêm | Ngoài lịch chạy có thể không có dữ liệu mới |
| Dữ liệu được chọn lọc | Traces có sampling hoặc sự kiện qua bộ lọc | Một sự kiện thực tế có thể không nằm trong tập dữ liệu được giữ |

Không áp cùng một tiêu chí “không có dữ liệu sau một phút là lỗi” cho mọi nguồn.

### Cẩn thận với hiển thị lấp khoảng trống

Một truy vấn hoặc biểu đồ có thể được cấu hình nội suy, giữ giá trị hoặc điền giá trị cho khoảng không có mẫu. Cách hiển thị này có thể hữu ích cho mục đích phân tích, nhưng không biến khoảng trống thành mẫu nguồn thật.

Khi điều tra freshness, cần biết biểu đồ đang dùng dữ liệu mới, dữ liệu tổng hợp hay cách lấp khoảng trống. Một đường biểu diễn liên tục chưa đủ để chứng minh nguồn gửi liên tục.

## 4. Bốn mốc thời gian để điều tra

Có thể mô tả đường đi bằng các mốc khái niệm:

```text
t_event: sự kiện xảy ra hoặc giá trị được đo tại nguồn.
t_collect: thành phần thu thập đọc hoặc nhận dữ liệu.
t_receive: một điểm tiếp nhận phía sau nhận dữ liệu.
t_visible: dữ liệu có thể được tìm thấy trong phép xem đang kiểm tra.
```

Không phải pipeline nào cũng cung cấp đầy đủ bốn mốc cho người dùng. Đây là mô hình để đặt câu hỏi; chỉ tính toán khi bạn thực sự có bằng chứng về các mốc tương ứng.

### Ví dụ dữ liệu đến muộn

| Mốc minh họa | Thời điểm |
| --- | --- |
| Ứng dụng ghi sự kiện | 09:00:00 UTC |
| Bộ thu nhận đọc bản ghi | 09:00:01 UTC |
| Điểm tiếp nhận phía sau nhận được dữ liệu | 09:03:04 UTC |
| Người dùng tìm thấy trong truy vấn phù hợp | 09:03:10 UTC |

Trong ví dụ, dữ liệu đã có ở nguồn từ 09:00. Không tìm thấy lúc 09:01 không chứng minh sự kiện chưa phát sinh. Nếu biết dữ liệu bị giữ ở chặng chuyển tiếp, có cơ sở để điều tra độ trễ ở chặng đó.

Các thời gian trên chỉ minh họa; không phải mức trễ được đảm bảo hoặc chấp nhận cho Datadog.

### Độ trễ chỉ có ý nghĩa khi đồng hồ và ngữ nghĩa phù hợp

Nếu có các mốc đáng tin cậy, có thể xem:

```text
Độ trễ từ nguồn tới điểm nhận = t_receive - t_event
```

Trước khi diễn giải, kiểm tra:

- Các mốc có cùng múi giờ hoặc đã được quy đổi đúng không?
- Đồng hồ các máy có sai lệch không?
- `timestamp` trong payload có thực sự là thời điểm xảy ra sự kiện không?
- Có bước parse làm thay đổi cách diễn giải thời gian không?

Một kết quả âm có thể phản ánh sai lệch đồng hồ hoặc sai cách hiểu timestamp. Nó không chứng minh dữ liệu đi ngược thời gian.

### Thời điểm đến khác thời điểm dùng để tìm kiếm

Một log vừa được tiếp nhận có thể mang timestamp cũ. Nếu truy vấn chỉ nhìn thời gian rất gần hiện tại, bản ghi có thể nằm ngoài kết quả dù vừa tới hệ thống.

Khi nghi ngờ đến muộn, mở rộng phạm vi theo thời điểm sự kiện đã biết và kiểm tra cách pipeline xác định timestamp. Không chỉ liên tục refresh cửa sổ “vài phút gần nhất”.

## 5. Xác định kỳ vọng trước khi gọi là chậm

Để nói dữ liệu đang trễ, cần một kỳ vọng có căn cứ:

- Nguồn phát theo chu kỳ hay theo sự kiện?
- Agent hoặc thư viện gom dữ liệu theo khoảng nào?
- Có hàng đợi hoặc bộ đệm trung gian không?
- Dữ liệu được xử lý và làm sẵn cho truy vấn như thế nào?
- Trong điều kiện bình thường, đã quan sát thời gian đến ra sao?
- Mức freshness nào cần thiết cho vận hành dịch vụ?

Không chọn một thời gian chờ tùy ý rồi coi quá thời gian đó chắc chắn là lỗi. Có thể kết luận “vượt kỳ vọng vận hành và cần điều tra”, nhưng nguyên nhân vẫn cần bằng chứng.

### Hai loại freshness khác nhau

Tuổi của sự kiện nghiệp vụ mới nhất có thể cao vì không có hoạt động. Tuổi của heartbeat mới nhất lại đo một kỳ vọng nguồn còn phát tín hiệu định kỳ.

```text
Tuổi sự kiện mới nhất:
Hiện tại trừ thời điểm sự kiện nghiệp vụ gần nhất.

Tuổi heartbeat mới nhất:
Hiện tại trừ thời điểm tín hiệu định kỳ gần nhất.
```

Hai chỉ số phục vụ hai câu hỏi khác nhau. Với một dịch vụ ít lưu lượng, heartbeat hoặc trạng thái nguồn có thể giúp phân biệt im lặng bình thường với mất thu thập, nếu chúng được thiết kế và quan sát phù hợp.

## 6. Vẽ đường dữ liệu và đặt bằng chứng ở từng chặng

```mermaid
flowchart LR
    A[Điều kiện nghiệp vụ hoặc lịch chạy] --> B[Nguồn tạo dữ liệu]
    B --> C[Agent / SDK / bộ thu nhận]
    C --> D[Đệm và chuyển tiếp]
    D --> E[Tiếp nhận và xử lý tại Datadog]
    E --> F[Dữ liệu có thể truy vấn]
    F --> G[Người dùng với quyền và bộ lọc]
```

Với mỗi mũi tên, hỏi:

1. Có bằng chứng dữ liệu đã tới đầu chặng không?
2. Có bằng chứng nó đã đi qua chặng không?
3. Nếu không, dữ liệu có thể đang chờ, bị loại hay chặng đó đang lỗi?

Bằng chứng nên cụ thể: một bản ghi, dấu hiệu bộ thu nhận đã nhận payload, trạng thái instance, lỗi forwarding hoặc kết quả tìm kiếm đúng phạm vi.

“Ứng dụng vẫn chạy” quá rộng để chứng minh một sự kiện đã được tạo. “Agent có CPU metrics” cũng quá rộng để chứng minh logs hoặc traces của ứng dụng đã được nhận.

### Xác định ranh giới chắc chắn

Ví dụ:

```text
Đã xác nhận:
Bản ghi có trong file ứng dụng lúc 09:00 UTC.

Chưa xác nhận:
Agent đã đọc bản ghi đó.

Bước tiếp theo:
Kiểm tra nguồn file, quyền đọc, trạng thái tailing và bộ lọc logs.
```

Cách ghi này giúp chọn đúng bước tiếp theo, thay vì vừa đổi API key, vừa restart ứng dụng, vừa mở rộng truy vấn mà không biết thay đổi nào có tác dụng.

## 7. Kiểm tra tình huống “dữ liệu chưa phát sinh”

Bắt đầu từ điều kiện tạo dữ liệu:

- Endpoint đã được gọi thật chưa?
- Công việc theo lịch đã chạy chưa?
- Nhánh ghi log hoặc tạo metric có được thực thi không?
- Nguồn chỉ ghi khi lỗi nhưng tình huống lỗi đã xảy ra chưa?
- Ứng dụng đã được instrument cho thao tác cần quan sát chưa?

Một request HTTP thành công không chứng minh mọi log hoặc span mong đợi đã được tạo. Có thể mã chỉ phát sự kiện ở một nhánh khác hoặc instrumentation chưa bao phủ thao tác đó.

### Ví dụ: tìm log lỗi khi chưa tạo lỗi

Bạn bật thu thập log cho một ứng dụng và chỉ tìm `level:error`. Lab mới chạy các request thành công nên không có log phù hợp.

Trước khi sửa Agent, tìm log bình thường cùng dịch vụ trong khoảng thời gian đó. Nếu có, bạn đã xác nhận được một phần pipeline. Sau đó tạo một tình huống lỗi được phép nếu mục tiêu bài thử yêu cầu log lỗi.

### Ví dụ: job chưa tới lịch

Một job chỉ phát metrics khi xử lý lúc ban đêm. Buổi chiều không có mẫu mới chưa đủ để kết luận mất thu thập. Cần so với lịch chạy, lần thực thi thực tế và thiết kế tín hiệu định kỳ nếu có.

Kết luận phù hợp là “chưa có sự kiện theo điều kiện đã biết”, không phải “pipeline chắc chắn khỏe”. Muốn xác nhận pipeline vẫn cần bằng chứng khác hoặc một phép thử thích hợp.

## 8. Kiểm tra tình huống “dữ liệu đang trễ”

Độ trễ có thể xuất hiện ở nhiều nơi:

| Chặng | Ví dụ nguyên nhân cần xem xét | Bằng chứng cần tìm |
| --- | --- | --- |
| Nguồn tới bộ thu nhận | Buffer ứng dụng, flush chưa diễn ra, bộ đọc chưa bắt kịp file | Dữ liệu có ở nguồn và trạng thái bộ thu nhận |
| Bộ thu nhận tới đích | Mạng gián đoạn, retry, backlog | Lỗi theo thời gian, hàng đợi hoặc dữ liệu chờ nếu có |
| Tiếp nhận và xử lý | Xử lý chưa hoàn tất hoặc điều kiện dữ liệu chưa đáp ứng | Trạng thái và bằng chứng phù hợp với sản phẩm |
| Tới kết quả truy vấn | Cửa sổ thời gian, độ phân giải hoặc cách truy vấn | Kết quả với phạm vi phù hợp và thời điểm xuất hiện |

Không giả định Agent giữ mọi dữ liệu vô thời hạn. Cơ chế đệm và retry có giới hạn khác nhau theo pipeline. Backlog vượt giới hạn có thể dẫn đến mất dữ liệu, không chỉ tăng độ trễ.

### Bằng chứng mạnh cho dữ liệu đến muộn

Một sự kiện có dấu mốc rõ ràng đã có tại nguồn ở thời điểm T, không xuất hiện trong phép xem đúng phạm vi lúc T cộng một khoảng, rồi sau đó xuất hiện với cùng dấu mốc và timestamp gốc. Kết hợp trạng thái pipeline có thể giúp xác định chặng gây trễ.

Tuy nhiên, việc một sự kiện đến muộn không chứng minh mọi sự kiện trong cùng khoảng đã đến. Cần kiểm tra số lượng, phạm vi hoặc cơ chế đảm bảo phù hợp nếu yêu cầu là tính đầy đủ.

Khi tính thống kê độ trễ trên dữ liệu đã nhận, nhớ rằng các sự kiện mất vĩnh viễn không có trong tập đó. Một độ trễ trung bình thấp không tự chứng minh không mất dữ liệu.

## 9. Kiểm tra tình huống “lỗi thu thập hoặc chuyển tiếp”

Tìm lỗi ở đúng thành phần:

- Logs: nguồn file, quyền đọc, đường dẫn, định dạng và bộ lọc.
- Integration metrics: cấu hình check, instance, quyền hoặc xác thực vào nguồn.
- Traces: instrumentation, đích gửi của tracer, đầu vào Trace Agent và chuyển tiếp.
- Mọi luồng liên quan: site, organization, endpoint, proxy, DNS và TLS theo đường kết nối thực tế.

Trên một số triển khai Linux, các lệnh sau hỗ trợ đọc trạng thái và cấu hình integration:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

Cách gọi và output khác nhau theo môi trường. Hãy đọc trạng thái của đúng Agent và instance, đặc biệt là lần thực thi gần nhất, lần thành công gần nhất và lỗi hiện tại.

### Phân biệt lỗi nguồn với lỗi đích

Một check báo không đăng nhập được cơ sở dữ liệu có thể đang lỗi ở tài khoản nguồn. Đổi API key Datadog không giải quyết được chặng đó.

Một check thu thập thành công nhưng forwarder không kết nối được đích là lỗi ở chặng sau. Khởi động lại cơ sở dữ liệu cũng không phải hành động có cơ sở chỉ từ bằng chứng này.

### Lỗi hiện tại khác lỗi lịch sử

Bộ đếm lỗi tích lũy có thể còn lớn sau khi vấn đề đã được sửa. Cần kiểm tra thời gian, lỗi mới có tiếp diễn không và dữ liệu mới đã đến chưa.

Tương tự, tổng số lần gửi thành công lớn không loại trừ lỗi mới phát sinh. Mọi kết luận cần gắn với cửa sổ điều tra.

## 10. Thiết kế một phép thử nhỏ có dấu mốc

Khi dữ liệu tự nhiên quá ít hoặc khó nhận diện, tạo một sự kiện lab trong phạm vi được phép. Phép thử nên có:

- Thời điểm bắt đầu và kết thúc có múi giờ.
- Nguồn, dịch vụ, môi trường rõ ràng.
- Một dấu mốc nhận diện đặt ở nơi phù hợp.
- Kỳ vọng về loại dữ liệu sẽ được tạo.
- Số lượng nhỏ và điều kiện kết thúc.

Ví dụ bản ghi nguồn minh họa:

```json
{
  "timestamp": "2026-02-10T09:00:00Z",
  "service": "collection-lab",
  "env": "lab",
  "message": "collection verification event",
  "lab_event_id": "collection-check-001"
}
```

Dấu mốc `lab_event_id` ở đây giúp tìm một sự kiện cụ thể trong logs. Nó không tự trở thành trace ID Datadog và không tạo liên kết tracing tự động.

Không đưa một ID mới cho từng phép thử vào tag của mọi metric. Định danh chi tiết phù hợp hơn với dữ liệu sự kiện được thiết kế cho việc tìm từng bản ghi; tag metric nên có cardinality được kiểm soát.

### Quy trình phép thử

1. Ghi lại trạng thái và phạm vi trước khi tạo sự kiện.
2. Tạo một hoặc vài sự kiện đúng loại, không chứa dữ liệu nhạy cảm.
3. Xác nhận chúng đã được tạo tại nguồn.
4. Kiểm tra chặng thu nhận và chuyển tiếp phù hợp.
5. Tìm trong Datadog với đúng organization, thời gian và ngữ cảnh.
6. Ghi thời điểm xuất hiện hoặc ranh giới cuối cùng đã có bằng chứng.
7. Kết thúc phép thử và trả cấu hình chẩn đoán tạm thời về trạng thái phù hợp.

Không tiếp tục tạo thêm tải chỉ vì chưa thấy dữ liệu. Nếu một sự kiện có dấu mốc đã đủ để kiểm tra đường đi, hãy dùng bằng chứng đó để khoanh vùng.

## 11. Ba kết quả minh họa của cùng phép thử

### Kết quả A: chưa có bản ghi ở nguồn

Bạn dự kiến ứng dụng ghi log nhưng kiểm tra mã hoặc output nguồn cho thấy nhánh xử lý chưa được gọi.

Kết luận hiện tại: chưa xác nhận dữ liệu đã phát sinh. Bước tiếp theo là tạo đúng điều kiện hoặc kiểm tra instrumentation. Chưa có cơ sở đổ lỗi cho pipeline logs.

### Kết quả B: có ở nguồn, sau đó mới xuất hiện

Bản ghi có ở nguồn lúc 09:00 UTC. Pipeline có lỗi chuyển tiếp tạm thời và retry. Sau khi kết nối phục hồi, bản ghi xuất hiện trong khoảng thời gian sự kiện gốc.

Kết luận: có bằng chứng dữ liệu đến muộn cùng lỗi chuyển tiếp trong khoảng điều tra. Tiếp tục kiểm tra phần dữ liệu còn thiếu và giới hạn đệm; không khẳng định đã gửi bù toàn bộ chỉ từ một bản ghi.

### Kết quả C: có ở nguồn, Agent không đọc được

Nguồn đã có file và bản ghi, nhưng Agent báo không có quyền đọc đường dẫn đó. Dữ liệu chưa tới chặng thu nhận.

Kết luận: có lỗi thu thập tại quyền truy cập nguồn. Sau khi sửa quyền theo phạm vi cần thiết, kiểm tra Agent đọc được bản ghi mới và xác nhận kết quả đầu cuối.

Ba kết quả cho thấy cùng một màn hình trống có thể cần những hành động khác nhau.

## 12. Đừng nhầm dữ liệu bị chọn lọc với dữ liệu đang chờ

Một trace không được giữ do sampling có thể không xuất hiện dù request đã được xử lý. Một log bị loại theo quy tắc có thể không đến tập truy vấn. Dữ liệu quá cũ có thể nằm ngoài thời gian lưu tương ứng.

Trong các trường hợp này, chờ lâu hơn không làm dữ liệu tự xuất hiện. Cần kiểm tra chính sách và thời điểm áp dụng.

Hãy phân biệt:

```text
Chưa tới:
Có khả năng dữ liệu còn trên đường hoặc trong hàng đợi.

Không được giữ trong tập quan sát:
Dữ liệu có thể đã bị loại theo chính sách hoặc hết phạm vi lưu.

Không tìm đúng:
Dữ liệu có thể đang có nhưng truy vấn, quyền hoặc ngữ cảnh không phù hợp.
```

Mỗi trạng thái cần bằng chứng. Không dùng sampling làm lời giải thích mặc định cho mọi trace bị thiếu, cũng không tắt lọc toàn hệ thống trước khi biết dữ liệu đang bị loại ở đâu.

## 13. Kết luận và thông báo thiếu dữ liệu theo bối cảnh

Khi thiết kế dashboard hoặc cảnh báo, xác định trước cách diễn giải thiếu dữ liệu. Tùy loại monitor và khả năng được hỗ trợ, có thể cần cấu hình hoặc quy trình xử lý riêng cho no-data.

Những câu hỏi cần trả lời:

- Nguồn có được kỳ vọng phát dữ liệu đều đặn không?
- Khoảng chờ nào phản ánh freshness cần thiết?
- Ai phụ trách nguồn và ai phụ trách pipeline?
- Thiếu dữ liệu có cần đánh thức người trực hay chỉ cần điều tra trong giờ làm việc?
- Có tín hiệu độc lập nào giúp phân biệt ứng dụng ngừng hoạt động với đường thu thập ngừng hoạt động?

Không điền giá trị 0 chỉ để dashboard trông đầy đủ nếu điều đó che đi khả năng mất telemetry. Cũng không coi mọi khoảng không có log lỗi là dấu hiệu pipeline khỏe.

Một cảnh báo thiếu dữ liệu có ích cần mô tả kỳ vọng bị vi phạm và hướng kiểm tra ban đầu, thay vì chỉ ghi “không có dữ liệu”.

## 14. Mẫu báo cáo điều tra ngắn

```text
Nguồn / dịch vụ / môi trường:
Organization / site:
Loại dữ liệu:
Khoảng thời gian và múi giờ:
Kỳ vọng phát dữ liệu và căn cứ:

Đã xác nhận phát sinh tại nguồn:
Bằng chứng thu nhận:
Bằng chứng chuyển tiếp:
Kết quả truy vấn và bộ lọc:
Chính sách lọc / sampling / lưu giữ liên quan:

Ranh giới cuối cùng đã xác nhận:
Phân loại hiện tại:
Điều còn chưa biết:
Bước kiểm tra tiếp theo:
```

Ví dụ một kết luận vừa đủ:

> Đã xác nhận bản ghi lab có ở nguồn lúc 09:00 UTC. Chưa xác nhận Agent đọc được bản ghi. Nguồn file có thông báo lỗi quyền truy cập. Kiểm tra tiếp quyền của tài khoản Agent và trạng thái nguồn sau khi điều chỉnh.

Kết luận này cụ thể hơn “logs bị trễ” và chỉ rõ việc cần làm. Nó cũng tránh khẳng định một chặng phía sau đã lỗi khi chưa có dữ liệu tới chặng đó.

Không đưa secret hoặc payload nhạy cảm vào báo cáo. Chỉ bật debug trong phạm vi cần thiết, kiểm tra nội dung output và dừng cấu hình tạm thời khi phép thử kết thúc.

## 15. Bài tập thực hành tư duy

Phân loại các tình huống dưới đây và nêu bằng chứng tiếp theo cần tìm:

1. Không có log lỗi sau khi chỉ chạy request thành công.
2. Log có trong file, Agent báo lỗi quyền đọc.
3. Log có timestamp cũ nhưng vừa xuất hiện sau khi mạng phục hồi.
4. Request có phản hồi, nhưng ứng dụng chưa có instrumentation cho thao tác muốn trace.
5. Có traces trong organization A, người điều tra đang xem organization B.
6. Metric định kỳ không có mẫu mới, nhưng biểu đồ vẫn nối đường bằng cấu hình hiển thị.
7. Một trace đã bị loại theo chính sách giữ dữ liệu của luồng đang dùng.
8. Agent có metrics CPU nhưng không có logs ứng dụng.

Với mỗi trường hợp, viết:

- Điều đã biết.
- Điều chưa được chứng minh.
- Nhãn phân loại tạm thời phù hợp.
- Một bước kiểm tra có khả năng phân biệt các giả thuyết.

Bài làm đạt yêu cầu khi không coi màn hình trống là bằng chứng duy nhất, không xem giá trị nội suy là mẫu mới và không dùng dữ liệu CPU để xác nhận toàn bộ pipeline logs hoặc traces.

## 16. Tự kiểm tra

1. Không có mẫu dữ liệu khác một mẫu có giá trị 0 như thế nào?
2. Vì sao cần biết nguồn phát theo chu kỳ hay theo sự kiện?
3. Bốn mốc thời gian trong bài giúp tách các loại độ trễ ra sao?
4. Vì sao log vừa đến có thể nằm ngoài cửa sổ “gần đây” đang xem?
5. Cần bằng chứng gì để nói dữ liệu đã phát sinh tại nguồn?
6. Khi backlog có giới hạn, vì sao lỗi mạng có thể gây cả trễ lẫn mất dữ liệu?
7. Vì sao một bản ghi đến muộn chưa chứng minh toàn bộ dữ liệu đã được gửi bù?
8. Những trường hợp nào chờ thêm sẽ không làm dữ liệu xuất hiện?
9. Khi nào nên kết luận “chưa đủ bằng chứng” thay vì chọn một nguyên nhân chắc chắn?

Hãy trả lời bằng nguồn phát, mốc thời gian, chặng đã xác nhận và bước kiểm tra tiếp theo. Cách tiếp cận này giúp dữ liệu quan sát trở thành bằng chứng vận hành thay vì một màn hình để suy đoán.
