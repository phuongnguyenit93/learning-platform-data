# Vai trò của control plane và Observability Pipelines Worker

Khi logs từ nhiều nguồn cần được chuẩn hóa, lọc hoặc định tuyến trước khi tới nơi nhận, một hệ thống pipeline phải giải quyết hai việc khác nhau: quản lý cấu hình và thực sự xử lý dữ liệu.

Trong mô hình Datadog Observability Pipelines, control plane cung cấp khả năng quản lý pipeline theo tính năng được hỗ trợ. Observability Pipelines Worker là thành phần runtime được triển khai trong môi trường của tổ chức để nhận dữ liệu, áp dụng các bước xử lý và gửi tới những đích đã cấu hình.

Tách hai vai trò giúp biết thay đổi được quyết định ở đâu, payload đi qua đâu và ai chịu trách nhiệm khi một chặng lỗi. Bài học xét luồng logs; không mặc định mọi loại telemetry hoặc mọi connector đều được hỗ trợ bởi một phiên bản Worker bất kỳ.

## 1. Control plane và data plane là gì?

| Phạm vi | Câu hỏi chính | Vai trò trong bài |
| --- | --- | --- |
| Control plane | Hệ thống phải chạy cấu hình nào và ai được thay đổi? | Thiết kế/quản lý pipeline, phân phối hoặc làm cấu hình khả dụng, theo dõi trạng thái theo khả năng sản phẩm |
| Data plane | Dữ liệu đi qua đâu và được xử lý thế nào? | Worker nhận logs, chạy processors, buffer và gửi tới destinations |

Một cấu hình hợp lệ trong control plane chưa chứng minh mọi Worker đã nạp đúng. Một Worker đang chạy cũng chưa chứng minh logs đã đến đích với nội dung mong muốn.

```mermaid
flowchart TD
    U[Người quản lý hoặc quy trình cấu hình] --> CP[Datadog control plane]
    CP -->|Cấu hình và thông tin quản lý theo cơ chế hỗ trợ| W[Observability Pipelines Worker]
    W -->|Trạng thái và telemetry quản lý| CP
    S[Nguồn logs] -->|Payload| W
    W -->|Payload sau xử lý| D[Destination đã cấu hình]
```

Các mũi tên quản lý và mũi tên payload có mục đích khác nhau. Sơ đồ không thay cho bản đồ mạng/xác thực của triển khai thật.

## 2. Vai trò của control plane

### 2.1. Mô tả ý định xử lý

Một pipeline định nghĩa các phần như:

```text
Nguồn nhận dữ liệu
  → các bước parse/chuẩn hóa/lọc/che theo khả năng hỗ trợ
  → điều kiện định tuyến
  → các đích gửi
```

Control plane là nơi quản lý cấu hình và những thao tác được sản phẩm cung cấp. Tên điều khiển, cách kiểm tra, triển khai và phiên bản hóa phụ thuộc tính năng tài khoản cùng phiên bản.

Điều cần giữ trong quy trình là một cấu hình chuẩn có chủ sở hữu, phạm vi áp dụng và cách xác minh.

### 2.2. Quản lý thay đổi

Một thay đổi có thể sửa bộ lọc, mapping service, processor hoặc destination. Nó cần được xem theo ảnh hưởng dữ liệu, không chỉ tính hợp lệ của cấu hình.

Ví dụ, đổi một filter có thể làm giảm logs gửi ra nhưng cũng loại mất dữ liệu cho một metric hoặc cuộc điều tra. Đổi một processor đơn vị có thể làm duration sai dù đường gửi vẫn khỏe.

Control plane hỗ trợ quá trình cấu hình; người vận hành vẫn cần fixture, tiêu chí triển khai và kế hoạch khôi phục phù hợp.

### 2.3. Quan sát trạng thái quản lý

Thông tin trạng thái/telemetry từ Worker giúp biết triển khai nào đang hoạt động, có lỗi hay có chênh lệch cấu hình theo những gì hệ thống cung cấp.

Cần đọc tính mới của thông tin. Một trạng thái được báo trước khi Worker mất mạng không tự chứng minh Worker hiện vẫn nhận/gửi được dữ liệu.

### 2.4. Quản lý quyền thay đổi

Người xem sức khỏe pipeline không nhất thiết cần quyền thay destinations hoặc nội dung xử lý. Thay đổi cấu hình có thể ảnh hưởng cả dữ liệu và phạm vi gửi, nên quyền phải phù hợp nhiệm vụ.

Không coi một tag môi trường hoặc một filter giao diện là cơ chế phân quyền. Cần xác nhận quyền thực sự áp dụng theo khả năng tài khoản.

## 3. Vai trò của Observability Pipelines Worker

### 3.1. Nhận dữ liệu từ sources

Worker mở hoặc sử dụng các nguồn được cấu hình theo connector hỗ trợ. Một nguồn có thể là tuyến từ Agent, giao thức log hoặc thành phần trung gian khác.

Ví dụ mô hình:

```text
Ứng dụng → Datadog Agent thu logs → Worker → Datadog Logs
```

Agent và Worker có thể cùng xuất hiện nhưng không làm cùng mọi nhiệm vụ. Agent gần workload có thể đọc file/container và bổ sung metadata; Worker thực hiện các bước pipeline tập trung theo thiết kế.

Không chuyển mọi chức năng Agent sang Worker theo suy đoán. Metrics hạ tầng, tracing và những khả năng khác cần được xem theo đường thu tương ứng.

### 3.2. Thực thi processors

Worker áp dụng những bước có trong cấu hình đã nạp, chẳng hạn:

- Parse cấu trúc dữ liệu được hỗ trợ.
- Chuẩn hóa hoặc bổ sung thuộc tính.
- Chọn/lọc/lấy mẫu theo khả năng processor.
- Che hoặc biến đổi nội dung theo quy tắc.
- Định tuyến bản ghi tới destination phù hợp.

Các bước không tự có chỉ vì Worker được cài. Cần cấu hình, schema đầu vào và thứ tự có nghĩa.

### 3.3. Quản lý dòng dữ liệu ra

Worker gửi tới những destinations được hỗ trợ và đã cấu hình. Mỗi đích có endpoint, xác thực, giới hạn và phản hồi riêng.

Gửi thành công tới một destination không chứng minh mọi nhánh khác đều khỏe. Một pipeline có nhiều output cần quan sát theo từng nhánh.

### 3.4. Tiêu thụ tài nguyên thật

Worker dùng CPU, RAM, mạng và có thể dùng đĩa theo cơ chế buffer/cấu hình. Parse phức tạp, dữ liệu lớn hoặc output chậm có thể tạo sức ép.

Control plane không cung cấp thay công suất xử lý của các Worker tự triển khai. Quy mô và độ sẵn sàng của data plane cần được thiết kế theo workload.

## 4. Dữ liệu đi qua đâu?

Điểm hấp dẫn của một Worker trong môi trường tổ chức là có thể xử lý trước khi payload đi tới đích tiếp theo. Tuy nhiên, cần lập bản đồ dữ liệu thực tế.

### 4.1. Payload logs

Payload đi từ nguồn vào Worker, qua processors rồi tới destination được chọn. Destination có thể là Datadog hoặc một đích khác được hỗ trợ theo thiết kế.

Một rule che tại Worker chỉ tác động từ chặng đó trở đi. Nếu ứng dụng hoặc collector phía trước đã lưu nội dung gốc, Worker không tự sửa những bản sao đó.

### 4.2. Cấu hình và telemetry quản lý

Worker còn trao đổi thông tin quản lý theo cơ chế hỗ trợ: cấu hình, trạng thái, metrics hoặc metadata vận hành liên quan.

Không suy từ sơ đồ rằng mọi loại dữ liệu nhạy cảm chắc chắn không thể rời môi trường. Nội dung trong tên/tag, telemetry, chức năng preview/lấy mẫu hoặc đích đầu ra cần được kiểm tra theo cách sử dụng thực tế.

### 4.3. Bí mật

Có thể cần credential khác nhau cho source, destination và quan hệ quản lý. Cấp bằng cơ chế bí mật được deployment/Worker hỗ trợ, không ghi giá trị thật vào ví dụ hoặc log chẩn đoán.

Một khóa cho control plane không tự cấp quyền đọc nguồn cloud. Credential destination cũng không tự là quyền quản trị pipeline.

## 5. Bốn trách nhiệm quản lý cần phân rõ

| Trách nhiệm | Ví dụ công việc | Chủ sở hữu cần xác định |
| --- | --- | --- |
| Hợp đồng dữ liệu | Trường, đơn vị, loại sự kiện và điều kiện giữ | Nhóm ứng dụng/dữ liệu |
| Cấu hình pipeline | Processor, filter, routing và phụ thuộc | Nhóm quản lý pipeline |
| Runtime Worker | Cài đặt, phiên bản, mạng, tài nguyên và khả năng chịu lỗi | Nhóm nền tảng/vận hành |
| Destination | Quyền, endpoint, dữ liệu nhận được và giới hạn | Nhóm phụ trách nơi nhận |

Một tổ chức có thể gộp vai trò ở cùng nhóm, nhưng trách nhiệm vẫn cần được ghi rõ. Khi có lỗi, biết ai kiểm tra source, cấu hình hay runtime giúp thu hẹp nhanh hơn.

## 6. Luồng triển khai cấu hình có kiểm chứng

```text
Thiết kế cấu hình
  → kiểm tra fixture và điều kiện tương thích
  → làm cấu hình khả dụng qua cơ chế quản lý
  → Worker nhận và nạp
  → xác nhận cấu hình thực tế
  → xác nhận dữ liệu đầu cuối
```

Cách đẩy/lấy cấu hình cụ thể phụ thuộc phiên bản và phương thức triển khai. Không mặc định mọi Worker nhận cùng lúc hoặc đổi cấu hình nguyên tử trên toàn fleet.

### 6.1. Trạng thái mong muốn và thực tế

Một bản ghi thay đổi nên gồm:

- Pipeline/cấu hình đích.
- Phiên bản Worker tương ứng.
- Nhóm Worker hoặc môi trường áp dụng.
- Thông tin revision/hash/trạng thái nếu hệ thống cung cấp.
- Thời điểm xác nhận đã nạp.
- Fixture và kết quả ở destinations.

Nếu control plane hiển thị cấu hình mới nhưng Worker chưa nhận, data plane có thể vẫn chạy ý định trước. Không dùng hai trạng thái đó thay thế nhau.

### 6.2. Cấu hình không hợp lệ

Hành vi khi cấu hình không hợp lệ hoặc không tương thích phải được hiểu theo runtime: từ chối nạp, tiếp tục bản trước, lỗi thành phần hoặc hành vi khác được hỗ trợ.

Không giả định luôn tự quay về bản tốt hoặc luôn dừng an toàn. Thử trong lab và ghi cách phát hiện cùng khôi phục.

## 7. Ví dụ Worker xử lý logs checkout

Giả sử nguồn lab phát:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "request_completed",
  "duration_ms": 1200,
  "auth_token": "DEMO_ONLY_TOKEN",
  "message": "Synthetic checkout completed"
}
```

Ý định pipeline:

1. Nhận đúng nguồn logs.
2. Parse JSON theo hợp đồng.
3. Giữ các trường cần cho điều tra.
4. Che token tổng hợp theo rule được hỗ trợ.
5. Gửi tới destination lab.

### Vai trò từng phần

| Phần | Điều cần làm |
| --- | --- |
| Control plane/quy trình cấu hình | Quản lý ý định, phạm vi và phiên bản cấu hình |
| Worker | Thực sự nhận, parse, che và gửi bản ghi |
| Hệ thống triển khai | Cấp runtime, mạng, bí mật và tài nguyên |
| Destination | Tiếp nhận và cho phép kiểm tra dữ liệu theo chính sách |

Một màn hình preview có kết quả đúng giúp kiểm tra logic trong phạm vi của nó. Vẫn cần gửi fixture mới qua Worker thật để xác nhận nguồn, credential, mạng và destination.

## 8. Phân tích các tình huống lỗi

### 8.1. Control plane không kết nối được

Cần biết Worker có cấu hình đang dùng nào và hành vi khi mất kết nối quản lý theo phiên bản/triển khai. Một số thiết kế có thể tiếp tục xử lý với trạng thái hiện có trong điều kiện hỗ trợ, nhưng không nên hứa hoạt động offline vô hạn.

Kiểm tra:

- Dữ liệu source→Worker→destination còn chạy không?
- Worker có nạp/đổi cấu hình được không?
- Telemetry quản lý còn mới không?
- Điều kiện xác thực hoặc vận hành nào bị ảnh hưởng?

Mất đường quản lý và mất payload là hai hiện tượng cần quan sát riêng.

### 8.2. Worker dừng hoặc restart liên tục

Control plane vẫn có thể truy cập được trong khi payload không qua Worker. Kiểm tra tiến trình, tài nguyên, cấu hình và sự kiện runtime.

Nếu nguồn đã được chuyển sang Worker nhưng chỉ có một Worker, đó có thể là điểm gián đoạn của tuyến logs. Khả năng sẵn sàng data plane phải được thiết kế riêng.

### 8.3. Destination chậm hoặc từ chối

Worker có thể buffer/retry theo khả năng và cấu hình. Hàng đợi tăng, độ trễ tăng hoặc dữ liệu bị bỏ khi vượt giới hạn là những tín hiệu cần đọc.

Với nhiều destinations, cần hiểu một nhánh chậm ảnh hưởng nhánh khác thế nào. Không mặc định các nhánh độc lập hoàn toàn hoặc luôn có backpressure giống nhau.

### 8.4. Payload không đúng schema

Một bản ghi lỗi parse cần hành vi rõ: giữ nguyên, đi nhánh xử lý lỗi, bỏ hoặc lựa chọn khác theo processor hỗ trợ. Không để mất âm thầm dữ liệu mà người vận hành đang dựa vào.

Nếu fallback giữ raw data, kiểm tra nội dung có phù hợp chính sách dữ liệu trước khi gửi. Một rule che chỉ hoạt động sau parse có thể không bao phủ raw fallback như mong muốn.

### 8.5. Cấu hình mới làm mất dữ liệu cần thiết

Worker có thể chạy ổn và destination vẫn có logs, nhưng filter mới đã loại một loại sự kiện. Đây là lỗi ngữ nghĩa chứ không nhất thiết lỗi tiến trình.

Dùng fixture cả bản ghi giữ/bỏ/biến đổi để kiểm tra, không chỉ nhìn trạng thái runtime.

## 9. Buffer và backpressure là trách nhiệm data plane

Cần biết buffer giữ ở RAM hay đĩa, giới hạn, hành vi khi đầy và khi tiến trình dừng. Không có một bộ đệm hữu hạn nào hấp thụ mọi outage vô thời hạn.

Một mô hình ước lượng đơn giản:

```text
Dung lượng chờ tăng thêm ≈
  max(0, tốc độ vào - tốc độ ra) × thời gian
```

Nếu nguồn vào nhanh hơn đầu ra liên tục, hàng đợi sẽ tăng cho tới khi hệ thống chặn, bỏ hoặc gặp giới hạn theo cấu hình. Mô hình chưa tính overhead, nén và cấu trúc lưu thực tế.

Cần xác định ACK ở mỗi chặng bảo đảm điều gì. Một nguồn nhận xác nhận từ Worker không tự chứng minh bản ghi đã được destination lưu và truy vấn được.

## 10. Mở rộng và khả năng chịu lỗi

### 10.1. Nhiều Worker cần cơ chế phân phối nguồn

Có thể dùng các cách triển khai nhiều Worker theo khả năng được hỗ trợ. Cần xác định load balancing, partition/consumer hoặc cách gán nguồn phù hợp từng connector.

Không nhân nhiều Worker cùng đọc một nguồn rồi mặc định không có bản ghi lặp. Hai instance có thể đang xử lý cùng bản ghi nếu thiết kế nguồn không phân chia như mong muốn.

### 10.2. Control plane không thay thế HA của Workers

Một dịch vụ quản lý sẵn sàng không tạo công suất xử lý trên các máy/Pod đã dừng. Ngược lại, nhiều Worker khỏe không bảo đảm người dùng đang có quyền hoặc khả năng thay cấu hình khi cần.

Thiết kế cả đường quản lý và đường dữ liệu theo yêu cầu vận hành.

### 10.3. Failover phải giữ chính sách dữ liệu

Một tuyến bypass trực tiếp có thể bỏ qua bước che/lọc bắt buộc của Worker. Không dùng nó làm fallback mặc định chỉ vì muốn logs tiếp tục đi.

Nếu cần failover, thiết kế đường thay thế cùng những yêu cầu xử lý tương đương hoặc hành vi dừng/buffer phù hợp. Cần biết chính sách nào được giữ khi xảy ra lỗi.

## 11. Theo dõi Worker bằng các loại bằng chứng

| Lớp | Bằng chứng hữu ích |
| --- | --- |
| Runtime | Tiến trình/container, restart, CPU, RAM, đĩa |
| Cấu hình | Phiên bản nạp, lỗi áp dụng, chênh với trạng thái mong muốn |
| Sources | Tốc độ nhận, lỗi kết nối/parse, nguồn im lặng |
| Processors | Bản ghi biến đổi/bỏ/lỗi theo thông tin được cung cấp |
| Buffer | Độ đầy, tuổi dữ liệu, backpressure và dữ liệu bị bỏ |
| Destinations | Tốc độ gửi, retry, phản hồi lỗi và độ trễ |
| Đầu cuối | Fixture đến đúng đích với timestamp/field/nội dung đúng |

Tên metric hoặc trạng thái cụ thể cần theo bản triển khai. Một dashboard Worker không có CPU cao chưa đủ để kết luận nguồn hoạt động; có thể không có dữ liệu đang tới.

Dữ liệu sức khỏe gửi qua một đường lỗi cũng có thể mất. Giữ khả năng kiểm tra tại chỗ hoặc quy trình vận hành bổ sung phù hợp.

## 12. Một hợp đồng triển khai có thể ghi lại

Ví dụ tài liệu ý định, không phải schema cấu hình Worker:

```yaml
pipeline_intent:
  owner: observability-team
  scope:
    env: lab
    source: learning-checkout-api
  runtime:
    version: "<WORKER_VERSION_DA_CHON>"
    deployment_source: "<NGUON_CAU_HINH_CHUAN>"
  processing:
    - parse_supported_json
    - validate_required_context
    - mask_synthetic_token
  destination:
    alias: approved-lab-destination
  verification:
    - config_loaded
    - source_receives_probe
    - output_has_expected_fields
    - sensitive_fixture_value_is_masked
```

Cần chuyển ý định thành cấu hình thực theo nguồn/processor/destination được phiên bản hỗ trợ. Không thêm một khóa khái niệm vào runtime rồi kỳ vọng nó tự thực thi.

## 13. Quản lý bí mật, mạng và quyền

Phân tách ba mối quan hệ:

1. Nguồn được phép đưa dữ liệu tới Worker hoặc Worker được phép đọc nguồn.
2. Worker được phép gửi tới destination.
3. Worker/người quản lý được phép tham gia hệ thống quản lý cấu hình.

Mỗi quan hệ có endpoint, xác thực và quyền riêng. Cần kiểm tra DNS, TLS, proxy hoặc chính sách mạng từ vị trí thành phần thực chạy.

Không đặt khóa trong tên pipeline, tags hoặc fixture. Các chức năng thử mẫu/preview cũng cần dùng dữ liệu được phép để không vô tình mở rộng phạm vi nội dung nhạy cảm.

## 14. Những lỗi hiểu kiến trúc thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Control plane khỏe nghĩa logs đang đi | Payload phụ thuộc Worker, source và destination |
| Worker cài xong là đã có mọi xử lý | Cần cấu hình và schema đúng |
| Cấu hình đã lưu nghĩa fleet đã nạp | Phải xác nhận trạng thái thực từng phạm vi |
| Một destination gửi thành công là mọi nhánh khỏe | Cần quan sát từng output |
| Mất control plane luôn có cùng tác động với dừng Worker | Hai đường cần kiểm tra hành vi riêng |
| Buffer làm dữ liệu không thể mất | Buffer có giới hạn và semantics vòng đời |
| Thêm Worker tự tránh mọi bản sao | Nguồn cần cơ chế phân phối/đọc phù hợp |
| Bypass luôn là cách khôi phục an toàn | Có thể bỏ bước xử lý dữ liệu bắt buộc |
| Preview đúng nghĩa đường thật đúng | Cần fixture qua source và Worker thực |

## 15. Bài thực hành phân chia control plane và Worker

Trong môi trường được phép hoặc bằng thiết kế nếu chưa có runtime:

1. Vẽ riêng đường cấu hình/trạng thái và đường payload logs.
2. Xác định Worker chạy ở đâu, nguồn và destination nào được dùng.
3. Ghi chủ sở hữu cấu hình, runtime, dữ liệu và đích.
4. Chọn một fixture tổng hợp có kết quả xử lý biết trước.
5. Mô tả trạng thái mong muốn và bằng chứng Worker đã nạp đúng.
6. Tạo hoặc thiết kế phép thử dữ liệu qua Worker thực.
7. Xác nhận cả đầu ra nội dung và metadata, không chỉ trạng thái tiến trình.
8. Phân tích tác động khi control plane mất kết nối, Worker dừng và output chậm.
9. Ghi giới hạn buffer cùng chính sách khi không xử lý được.
10. Đề xuất cách mở rộng/failover mà vẫn giữ yêu cầu dữ liệu.

Bài học hoàn tất khi người học chỉ ra được ai quản lý ý định và thành phần nào thực sự xử lý từng bản ghi. Tách control plane với Observability Pipelines Worker giúp thiết kế pipeline Datadog có trách nhiệm rõ, thay đổi có kiểm chứng và vận hành theo sức khỏe thực của cả đường quản lý lẫn đường dữ liệu.