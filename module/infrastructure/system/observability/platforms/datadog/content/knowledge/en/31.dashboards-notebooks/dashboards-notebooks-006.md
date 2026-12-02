# Đánh dấu deployment và sự kiện lên đồ thị

Một spike lỗi có thể xuất hiện ngay sau release, đổi feature flag, tăng số replicas hoặc sửa cấu hình database. Đặt các thay đổi liên quan lên cùng trục thời gian với metrics giúp tìm những giả thuyết cần kiểm tra nhanh hơn.

Dấu mốc chỉ có giá trị khi biết đó là thay đổi gì, ảnh hưởng service/environment nào và timestamp biểu diễn giai đoạn nào. Một vạch “deployment” không có version hoặc bị gắn vào thời điểm nhận event có thể làm người điều tra hiểu sai thứ tự diễn biến.

Trong Datadog, có thể dùng deployment information theo version, Change Tracking/Change Overlays và event overlays của Timeseries. Bài này hướng dẫn chọn nguồn dấu mốc, gắn ngữ cảnh và sử dụng chúng để điều tra thay đổi mà không nhầm tương quan thời gian với nguyên nhân.

## 1. Phân biệt ba loại thông tin trên đồ thị

| Loại | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Timeseries | Hệ thống đang có giá trị/xu hướng nào? | Error ratio, p95 latency, CPU |
| Change/event overlay | Điều gì xảy ra tại thời gian liên quan? | Release nhận traffic, flag đổi, scale event |
| Line/range marker | Giá trị hoặc vùng tham chiếu là gì? | Ngưỡng latency 500 ms hoặc khoảng giá trị cần chú ý |

Trong Timeseries editor, phần Markers dùng line/range theo giá trị; Event Overlays dùng queries để hiển thị sự kiện theo thời gian. Không dùng một đường ngưỡng trục giá trị thay cho một deployment event. [Timeseries overlays and markers](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Một deployment cũng có thể tạo nhiều loại tín hiệu: pipeline lifecycle events, version xuất hiện trong traces và change record từ integration. Chúng bổ sung cho nhau nhưng không mặc định có cùng timestamp hoặc cùng ý nghĩa.

### Bắt đầu bằng câu hỏi điều tra

Ví dụ dashboard checkout lab cần trả lời:

```text
Sau thay đổi nào error ratio/latency bắt đầu khác thường?
Thay đổi ảnh hưởng version, region hoặc nhóm traffic nào?
Pipeline đã xong nhưng traffic còn chạy bản cũ hay không?
Sau rollback, traffic và triệu chứng đã hồi phục tới đâu?
```

Chỉ đưa các nguồn changes có thể hỗ trợ câu hỏi đó vào overlay mặc định. Một timeline chứa mọi event trong organization thường quá nhiễu để thấy thay đổi liên quan.

## 2. Xác định timestamp của từng giai đoạn

Một release có thể đi qua:

```mermaid
flowchart LR
    B[Build artifact] --> S[Bắt đầu deploy]
    S --> C[Canary bắt đầu nhận traffic]
    C --> F[Hoàn tất rollout theo pipeline]
    F --> O[Quan sát sau rollout]
    O --> R[Rollback nếu quy trình yêu cầu]
```

Định nghĩa dấu mốc cần rõ:

| Mốc | Ý nghĩa | Không tự chứng minh |
|---|---|---|
| Build completed | Artifact đã được tạo | Artifact đã chạy ở environment mục tiêu |
| Deploy started | Quy trình bắt đầu | Version mới đã nhận request |
| First traffic observed | Có telemetry ghi nhận version | Mọi instances đã rollout xong |
| Rollout completed | Điều kiện hoàn tất của hệ thống deploy đạt | Mọi nhóm người dùng không còn lỗi |
| Rollback started/completed | Quy trình quay lại bản trước | Traffic, cache và dependency đã phục hồi hoàn toàn |

Tên event nên nêu giai đoạn, chẳng hạn “Checkout canary traffic enabled”, thay vì tất cả đều ghi “Deploy”. Nếu chỉ có một event, ghi rõ nó đại diện giai đoạn nào.

### Event time và ingest time

Timestamp nguồn nên phản ánh lúc thay đổi thực sự xảy ra theo contract, còn ingest time cho biết lúc Datadog nhận được dữ liệu. Nếu pipeline hoặc mạng gửi muộn, lấy thời điểm nhận làm deployment time có thể đảo thứ tự với spike lỗi.

Dùng timezone rõ hoặc UTC/ISO 8601, đồng bộ clock của nguồn và giữ thời gian nguồn khi API/integration hỗ trợ. Không lấy thời gian laptop của người đang viết ghi chú làm timestamp thay thế cho event hệ thống.

Nếu timestamp chỉ là ước lượng, ghi đó là annotation/ước lượng. Không làm một ghi chú thủ công trông như deployment record có độ chính xác mà dữ liệu không cung cấp.

## 3. Chuẩn hóa service, environment, version và change identity

Bộ tags nền tảng gồm `env`, `service`, `version` giúp nối deployment với metrics, logs và traces. Datadog dành `version` cho application version và kỳ vọng những bản code khác nhau có version khác nhau. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Một hợp đồng event/release lab:

| Trường hoặc metadata | Ví dụ | Vai trò |
|---|---|---|
| Service | `checkout-api` | Ghép với service đang vẽ metrics |
| Environment | `lab` | Tránh lẫn staging/production |
| Version/artifact | `lab-42` | Biết bản code/config được quan sát |
| Deployment/change ID | `checkout-lab-run-42` | Correlate các giai đoạn cùng một lần thay đổi |
| Stage/outcome | `started`, `traffic-enabled`, `completed`, `rolled-back` | Phân biệt lifecycle và kết quả |
| Region/cluster nếu cần | Nhóm triển khai cụ thể | Khoanh vùng tác động |
| Owner/source | Team và hệ thống phát | Chọn đầu mối điều tra |
| Links | Pipeline, commit, runbook hoặc change record | Đi tới bằng chứng chi tiết |

Bảng là contract thiết kế, không phải toàn bộ field names chuẩn của một API. Chọn mappings theo integration/schema thực tế.

### Version và deployment ID có thể khác nhau

Cùng một artifact/version có thể được redeploy nhiều lần hoặc rollout ở nhiều regions. Ngược lại, một change về feature flag/config có thể không làm code version đổi.

Dùng version để so hành vi của bản ứng dụng; dùng change/deployment ID để nối các giai đoạn của một lần thay đổi. Đừng thay version bằng request ID hoặc phát version mới cho từng pod chỉ để tăng số dấu mốc.

Nếu nhiều hệ thống cùng phát event cho một thay đổi, ghi nguồn và correlation để nhận ra các bản ghi liên quan. Deployment ID không tự làm API gửi event có idempotency; retries của pipeline có thể tạo duplicates nếu chưa có thiết kế tương ứng.

## 4. Quan sát deployment theo version trong APM

Khi service có version tags phù hợp, APM Service page có thông tin versions hoạt động, traffic và errors để so sánh. Các biểu đồ Requests/Errors theo version có thể đưa lên dashboards. [APM Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Điều này giúp theo dõi canary hoặc rollout song song: version mới đã có traffic chưa, error rate khác bản cũ thế nào và endpoints nào cần xem sâu.

### First/last seen là thời gian quan sát telemetry

APM hiển thị thời điểm đầu/cuối của traces có version tương ứng. Chúng là bằng chứng version được quan sát trong khoảng đó, không tự là thời điểm pipeline bắt đầu hoặc kết thúc deployment. [Service deployment information](https://docs.datadoghq.com/tracing/services/service_page/#deployments).

Traffic thấp, sampling/coverage hoặc delays của telemetry có thể làm thời điểm quan sát khác pipeline event. Khi điều tra, giữ cả hai và giải thích khác biệt thay vì ép chúng khớp bằng cách sửa timestamp tùy ý.

### So sánh có mẫu số

Error count của version mới lớn hơn có thể chỉ vì nó nhận nhiều traffic hơn. Dùng requests và error ratio trong cùng scope/version, cùng units và aggregation. Với latency, xác định average hay percentile và có đủ mẫu phù hợp không.

Ví dụ metric lab đã có tag version:

```text
sum:lab.checkout.requests{env:lab,service:checkout-api} by {version}.as_count()
```

Tên metric này là custom metric minh họa, không phải metric APM mặc định. Nếu dùng trace metrics thật, chọn đúng operation/resource và tags mà nguồn có. Không suy rằng mọi metric trên dashboard đều tự được group theo version vì traces đã có tag đó.

## 5. Bật Change Overlays cho service cần điều tra

Change Overlays cho phép bật timeline và các overlays thay đổi trên Timeseries của dashboard. Trong giao diện hiện hành, chọn Show Overlays rồi kiểm tra service được chọn. Datadog có thể đề xuất Most Relevant service dựa trên các queries; đó không bảo đảm luôn là service mà người điều tra đang quan tâm. [Dashboard Change Overlays](https://docs.datadoghq.com/dashboards/change_overlays/).

Các bước áp dụng:

1. Mở dashboard có ít nhất Timeseries phù hợp với chỉ số cần xem.
2. Chọn thời gian và scope của tình huống.
3. Bật overlays/timeline nếu capability có trên account/site.
4. Xác nhận service của change timeline và filters liên quan.
5. Click change để xem details và đi tới nguồn bằng chứng.

Với dashboard nhiều services, chọn service có chủ đích. Một dashboard tổng quan có nhiều widgets về API A có thể khiến auto-selection chọn A trong khi spike đang nằm ở dependency B.

### Không giả định mọi loại thay đổi đều tự xuất hiện

Change Tracking nhận các loại thay đổi từ những sources/integrations tương ứng: deployments, feature flags, cấu hình, database, scaling và những thay đổi khác có điều kiện thu riêng. Cần đối chiếu source và requirements của từng loại. [Tracked change types](https://docs.datadoghq.com/change_tracking/change_types/).

Bật overlay chỉ thay cách nhìn dữ liệu hiện có, không tự tạo một lịch sử thay đổi chưa được thu. Nếu team chưa gửi hoặc chưa bật nguồn config changes, việc timeline trống không chứng minh không có config change.

### Change Tracking cũng có thể là data source

Ngoài overlay, có thể dùng Change Tracking trong supported widgets của dashboard hoặc Notebook. Cấu hình theo service và các filters cần thiết; chọn graph/table/list phù hợp khi mật độ thay đổi cao. [Change Tracking widgets](https://docs.datadoghq.com/change_tracking/#widgets).

Giữ chart hiệu năng bên cạnh một bảng thay đổi có links khi overlay quá dày. Mục tiêu là đi từ điểm bất thường tới change details, không phải chất nhiều vạch lên mọi graph.

## 6. Thêm event overlay bằng query

Với Timeseries, mở editor, tìm Event Overlays, chọn Add Event Overlay và nhập query đã kiểm tra. Overlays có thể bổ sung ngữ cảnh cho các data sources của Timeseries, không chỉ metrics. [Event overlays in graph queries](https://docs.datadoghq.com/dashboards/querying/#event-overlays).

### Kiểm tra query trong Events Explorer trước

Bắt đầu từ query đơn giản:

```text
service:checkout-api env:lab
```

Thu hẹp bằng tag của nguồn event lab, ví dụ:

```text
service:checkout-api env:lab change_kind:feature_flag
```

`change_kind` là tag tùy biến trong ví dụ ở phần sau, không phải field bắt buộc của mọi integration. Đọc event thực để biết tag/attribute nào có và dùng đúng cú pháp.

Events Explorer dùng search syntax tương tự logs: Boolean operators, tag `key:value` và attributes với `@` khi cần. Ví dụ source hiện hành có dạng `source:jenkins`; không chép cú pháp event-stream cũ từ dashboard/script lâu năm mà chưa kiểm tra. [Events search syntax](https://docs.datadoghq.com/events/explorer/searching/), [Event query migration](https://docs.datadoghq.com/events/guides/migrating_to_new_events_features/).

Với tags search, cũng có thể dùng dạng explicit theo tag đã được gửi:

```text
tags:(service:checkout-api AND env:lab)
```

Chỉ thêm điều kiện khi biết dữ liệu có trường đó. Một query tìm tiêu đề chứa “deploy” có thể bỏ lỡ deployment do integration đặt tên khác hoặc bắt nhầm một cảnh báo nhắc tới deployment.

### Dùng template variables nhưng vẫn đọc expanded query

Overlay phải đi cùng service/environment của graph. Chọn variables trong editor theo cơ chế được hỗ trợ; tài liệu Timeseries có dạng `tags:$<TEMPLATE_VARIABLE>` để lọc event theo variable. [Timeseries event overlay configuration](https://docs.datadoghq.com/dashboards/widgets/timeseries/#event-overlay).

Sau khi đổi environment/service, kiểm tra cả metric query và overlay query. Một graph đã đổi sang lab nhưng overlay còn production có thể tạo giả thuyết sai về một change không liên quan.

Không mặc định chọn version trên dashboard luôn là filter thích hợp cho mọi events. Khi so bản cũ và mới, có thể cần events của cả lần rollout và rollback, với version tags khác nhau. Giữ phạm vi hiển thị có chủ đích và ghi ngoại lệ.

### Chọn subset dễ đọc

Nếu một deploy tạo hàng nghìn pod events, đừng mặc định overlay tất cả lên graph error ratio. Dùng release-level change để đánh dấu chính, giữ pod details ở một view khác và link từ change record.

Bổ sung bảng/list sự kiện cùng scope để đọc title, timestamp, source và links. Một vạch trên graph chỉ là điểm vào; event details mới cho biết stage/outcome và nguồn của nó.

## 7. Gửi custom change events khi nguồn chưa có integration phù hợp

Ưu tiên nguồn change/integration phù hợp trước. Nếu cần custom event, thiết kế schema, thời gian và correlation rồi dùng Events API hiện hành của đúng site.

Tài liệu hiện hướng dẫn Events V2 cho triển khai mới; endpoint V1 đã deprecated và chỉ còn cho organizations đã dùng trước đó. V2 có category-specific schema và endpoint intake riêng, nên không chỉ đổi số phiên bản trong một URL V1 cũ. [Post an event API](https://docs.datadoghq.com/api/latest/events/post-an-event/).

### Ví dụ: thay đổi feature flag phục vụ canary

Payload minh họa dưới đây mô tả flag tăng từ 10% lên 50% trong lab. Nó không tuyên bố toàn bộ code deployment đã hoàn tất, và cũng chưa chứng minh tỷ lệ requests thực đo được đúng bằng 50%.

```json
{
  "data": {
    "type": "event",
    "attributes": {
      "category": "change",
      "integration_id": "custom-events",
      "title": "Checkout lab canary flag increased to 50 percent",
      "timestamp": "2026-11-29T03:00:00Z",
      "tags": [
        "env:lab",
        "service:checkout-api",
        "version:lab-42",
        "change_kind:feature_flag",
        "change_stage:traffic-enabled"
      ],
      "attributes": {
        "changed_resource": {
          "type": "feature_flag",
          "name": "checkout_canary"
        },
        "impacted_resources": [
          {"type": "service", "name": "checkout-api"}
        ],
        "prev_value": {"percentage": 10},
        "new_value": {"percentage": 50},
        "change_metadata": {
          "change_id": "checkout-lab-run-42",
          "stage": "traffic-enabled"
        }
      }
    }
  }
}
```

Timestamp trong payload là mốc ví dụ, phải thay bằng thời gian thay đổi thực khi áp dụng. V2 dùng ISO 8601 và giới hạn độ cũ của event theo API; không dùng một payload lịch sử cố định để gửi lại tùy thời điểm.

Schema của custom changes quy định các resource types được hỗ trợ. Đừng tự đặt `changed_resource.type=deployment` nếu endpoint/version không định nghĩa giá trị đó. Dùng deployment source/integration tương ứng cho code deployments, hoặc biểu diễn đúng một configuration/feature-flag change theo schema phù hợp.

`change_id`, `stage`, `change_kind` và `change_stage` trong ví dụ là conventions của lab. Trường impacted service giúp gắn change đúng nơi; chỉ nhắc service trong title chưa chắc đã tạo quan hệ mà Change Tracking cần.

### Pipeline cần ghi đúng outcome và xử lý gửi lỗi

Thiết kế phát event theo giai đoạn thực của hệ thống deploy, không gửi “success” từ bước build khi rollout chưa xảy ra. Nếu workflow bị fail/cancel trước traffic, ghi đúng trạng thái thay vì phát completed event ở mọi nhánh cleanup.

Một lần gửi bị timeout không chứng minh intake chưa nhận dữ liệu. Trước khi retry, hiểu semantics grouping/deduplication của API/integration và giữ correlation ổn định. Đừng giả định một custom `change_id` tự là idempotency key.

Ghi lỗi event publishing để theo dõi coverage của timeline. Một release thành công nhưng không có event phải được phân biệt với release không chạy. Nếu organization coi publishing là điều kiện bắt buộc, xử lý theo policy pipeline đã định nghĩa; không âm thầm bỏ qua failure rồi xem timeline như lịch sử đầy đủ.

### Giữ event nhỏ, có thể điều hướng

Event nên có thông tin nhận diện và links cần thiết, không chứa toàn bộ CI logs, environment dump, access token hoặc nội dung khách hàng. Dùng links tới commit/pipeline/runbook được phân quyền phù hợp.

Nếu một thay đổi ảnh hưởng nhiều services, chọn cách ghi impacted resources theo nguồn/schema hỗ trợ và giữ scope rõ. Không phát một title chung “production deploy” rồi mong mọi dashboard tự biết phần nào liên quan.

## 8. Đồng bộ time range và ngữ cảnh hiển thị

Đặt graph và timeline vào khoảng thời gian chứa cả phần trước và sau change. Với điều tra cụ thể, dùng fixed range và timezone rõ; một link “Past 1 hour” được mở muộn có thể không còn chứa deployment.

Một Notebook ghi điều tra nên lưu:

```text
Scope: env:lab, service:checkout-api, region/version nếu có
Khoảng thời gian và timezone:
Nguồn event/change và ý nghĩa timestamp:
Change/deployment IDs:
Metric queries, units và aggregation:
Links tới change details, log/trace examples:
```

Kiểm tra local/global time của widgets. Overlay không thấy event có thể do event ngoài time range, delay ingest hoặc scope query sai, không chỉ do nguồn phát lỗi.

Nếu dùng Compare Time để so trước/sau hoặc chu kỳ trước, giữ traffic mix và điều kiện vận hành trong nhận định. So một giờ ít traffic với giờ cao điểm rồi gán chênh lệch cho deployment sẽ thiếu bằng chứng.

## 9. Đọc tác động của rollout bằng nhiều bằng chứng

Một mốc change giúp thu hẹp khoảng điều tra. Để kết luận thay đổi gây vấn đề, cần nối thêm dữ liệu về nhóm bị ảnh hưởng và cơ chế lỗi.

Trình tự đề xuất:

1. Xác định change stage và thời gian nguồn.
2. Kiểm tra version/group nào bắt đầu nhận traffic.
3. So traffic, error ratio và latency theo nhóm phù hợp.
4. Mở logs/traces trong khoảng liên quan để tìm failure cụ thể.
5. Đối chiếu các thay đổi đồng thời ở dependency/config/feature flags.
6. Ghi giả thuyết, mức tin cậy và bước kiểm chứng tiếp.

### Canary cần đối chứng đúng nhóm

So canary với bản đang phục vụ trong cùng khoảng giúp giảm một số khác biệt về tải theo thời gian, nhưng còn phải kiểm tra routing, loại requests, regions và dữ liệu người dùng. Canary chỉ nhận một nhóm đặc biệt có thể có workload khác bản cũ.

Một canary ít requests chưa đủ để dùng p99 hoặc số errors rất nhỏ làm kết luận chắc chắn. Ghi volume và khoảng quan sát, dùng cùng định nghĩa error/latency giữa các versions.

Nếu một flag mới chỉ tác động tới 10% traffic, toàn-service average có thể che ảnh hưởng của nhóm đó. Tìm cohort/tag hoặc request context phù hợp nếu hệ thống thu được, thay vì chỉ nhìn một đường trung bình rồi cho rằng rollout không có tác động.

### Rolling deployment có giai đoạn chồng lấp

Trong rolling rollout, nhiều versions có thể cùng hoạt động. Một event “completed” của pipeline chưa chứng minh mọi metrics, logs hoặc background jobs đã đổi version tức thì.

Xem sự thay đổi traffic của từng version và phạm vi instance/region. Nếu graph đang lọc riêng bản mới nhưng overlay không ghi rõ region, dễ gán lỗi của vùng khác cho deployment đang xem.

### Rollback là thêm một thay đổi cần quan sát

Đánh dấu rollback bằng event/stage riêng, giữ liên kết tới lần deploy ban đầu. Sau đó kiểm tra traffic có quay lại version mong muốn không và triệu chứng phục hồi ở những nhóm nào.

Recovery sau rollback bổ sung bằng chứng nhưng vẫn cần xem tác động của cache, database changes hoặc các thao tác đồng thời. Một migration hoặc thay đổi dữ liệu có thể không được đảo ngược chỉ bằng quay lại binary cũ.

Không dùng một dấu mốc gần spike nhất để tự động chọn nguyên nhân hoặc quyết định rollout tiếp. Phân tích impact và hành động cần theo quy trình vận hành của dịch vụ.

## 10. Tình huống minh họa trên một timeline

Giả sử lab có diễn biến:

| Thời gian | Dữ kiện giả định |
|---|---|
| 10:00 | Pipeline bắt đầu deploy `lab-42` |
| 10:02 | APM bắt đầu thấy requests có version mới |
| 10:03 | Flag canary tăng phạm vi phục vụ |
| 10:04 | Error ratio tăng ở một region |
| 10:05 | Có thêm config change của connection pool |
| 10:08 | Rollback bắt đầu |
| 10:10 | Traffic bản mới giảm, lỗi còn tồn tại ở một nhóm |

Không thể kết luận chỉ từ bảng rằng code deploy hay config change là nguyên nhân. Cần hỏi:

- Lỗi đã xuất hiện ở bản mới trước 10:05 hay chỉ sau config change?
- Bản cũ trong cùng region có cùng error không?
- Requests lỗi có đi qua dependency vừa đổi không?
- Sau rollback, nhóm còn lỗi đang chạy version/config nào?
- Timeline đang dùng event time hay receipt time, clock có nhất quán không?

Một trace có timeout ở connection pool, gắn đúng service/version/region và cùng request log, giúp điều tra sâu hơn. Tuy nhiên, một trace mẫu không tự chứng minh toàn bộ traffic có cùng nguyên nhân.

### Đọc đúng độ phân giải graph

Nếu metrics được rollup theo bucket 5 phút, một điểm đặt ở đầu bucket có thể đại diện nhiều thời điểm bên trong. Event timestamp có thể chính xác tới giây, nhưng đồ thị metrics không có cùng độ phân giải.

Zoom để xem chi tiết dữ liệu còn có và đọc bucket boundaries trước khi nói lỗi bắt đầu “trước deployment vài giây”. Cũng phân biệt bucket cuối còn partial data với một đoạn đã ổn định.

Khi ghi nhận định, dùng ngôn ngữ tương xứng: “error ratio tăng trong bucket chứa canary expansion” chính xác hơn “flag chắc chắn gây lỗi tại đúng giây này” nếu chưa có dữ liệu mịn.

## 11. Kiểm tra các lỗi hiển thị dấu mốc

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Event có trong Explorer nhưng không có trên graph | Time range, overlay query, tags, quyền và widget configuration |
| Change Overlay chọn nhầm service | Most Relevant auto-selection và service search hiện tại |
| Graph lab có events production | Env/service variables và expanded overlay filter |
| Marker xuất hiện sau spike quá xa | Event timestamp nguồn, receipt time, timezone và ingest delay |
| Thời điểm pipeline khác APM first seen | Stage semantics, traffic/coverage và độ trễ telemetry |
| Một deploy tạo nhiều vạch giống nhau | Nhiều sources/stages, publish retries hoặc grouping/dedup chưa phù hợp |
| Redeploy cùng version không dễ thấy ở APM | Version history không phải đầy đủ lịch sử mọi pipeline run; cần change lifecycle tương ứng |
| Chỉ thấy build event, không biết rollout | Nguồn phát chưa mô tả các giai đoạn phục vụ |
| Mở event nhưng thiếu service association | Tag/impacted resource/schema của nguồn |
| Một số users không xem được details/links | Quyền ở Datadog và hệ thống pipeline/repository đích |

Khi event đến trễ, kiểm tra có bỏ trống timestamp khiến API dùng receipt time hay không. Với V2, dùng đúng kiểu timestamp của schema; không đưa field POSIX của payload V1 cũ sang rồi mong nó có cùng semantics.

Nếu dashboard được quản lý bằng API/IaC, đối chiếu schema hiện hành khi sửa overlays. Tài liệu Timeseries đánh dấu field `events` cũ là deprecated và hướng tới overlay request type; đồng bộ cấu hình nguồn thay vì chỉ sửa UI rồi để lần apply sau ghi đè. [Timeseries API schema](https://docs.datadoghq.com/dashboards/widgets/timeseries/#api).

### Kiểm tra coverage của nguồn change

Timeline thiếu event có thể do không có thay đổi, nhưng cũng có thể do nguồn chưa bật, pipeline chưa gửi, tag sai, event bị từ chối hoặc người xem không có quyền. Cần kiểm tra nguồn phát và dữ liệu nhận trước khi khẳng định “không có deploy”.

Đừng sửa timestamp hoặc scope chỉ để overlay đứng đúng cạnh spike. Nếu bản ghi nguồn sai, sửa theo quy trình có thể kiểm toán; nếu chỉ có ghi chú ước lượng, giữ nhãn phân biệt với event tự động.

## 12. Thực hành đánh dấu một thay đổi lab

Dùng dashboard và service lab có metrics/traces được phép xem. Không cần deployment production hoặc thay flag thật của khách hàng để làm bài.

### A. Chọn một metric và một loại change

Ví dụ chọn error ratio hoặc latency của `checkout-api` và một canary/feature-flag change của lab. Ghi service/env, metric contract, event source, version/change ID và ý nghĩa timestamp.

Nếu dùng dữ liệu giả lập, ghi rõ đó là dữ liệu lab. Nếu không có nguồn changes được bố trí, hoàn tất thiết kế query/schema và ghi phần chưa kiểm chứng; không tạo dấu mốc tưởng tượng rồi mô tả như lịch sử deploy thật.

### B. Xác nhận source data trước overlay

Tìm event/change trong Explorer hoặc view nguồn, đọc title, tags, timestamp và impacted service. Đối chiếu với pipeline/change record của lab để biết giai đoạn nào đã xảy ra.

Với custom Events V2, kiểm tra schema và endpoint/site của môi trường trước khi phát. Payload trong bài là ví dụ cấu trúc, không phải một event lịch sử cần gửi lại nguyên xi. Secrets và API credentials không nằm trong dashboard hay Notebook.

### C. Bật overlay trên graph

Chọn fixed time range có phần trước/sau change, thêm overlay bằng query đã trả đúng event. Nếu dùng Change Overlays, kiểm tra service được chọn và data source có sẵn.

Click dấu mốc, xác nhận details tương ứng change ID và stage. Thử đổi env/service variable hoặc mở một khoảng không chứa event để chắc rằng filters và time range thực sự điều khiển kết quả.

### D. So sánh hiệu năng trong phạm vi phù hợp

Xem traffic/error/latency theo version hoặc nhóm có tags phù hợp. Ghi điều đã thấy trước và sau change, đồng thời kiểm tra logs/traces của ví dụ liên quan nếu có.

Không cần tạo lỗi thật. Một thay đổi không làm metrics xấu đi vẫn có thể dùng để chứng minh overlay và correlation metadata hoạt động; nó chưa kiểm chứng khả năng phát hiện regression trong mọi tình huống.

### E. Kiểm tra một trường hợp ranh giới

Chọn một tình huống lab phù hợp: event gửi trễ có timestamp nguồn, hai stages cùng change ID, hoặc redeploy cùng version nhưng deployment ID khác. Xác nhận cách graph/details biểu diễn và ghi điều cần lưu ý khi điều tra.

Không cố gây duplicate production events hoặc thay configuration dùng chung để minh họa. Nếu tình huống chỉ được phân tích từ payload mẫu, ghi rõ chưa có run thực tế.

### F. Lưu Notebook điều tra

Lưu graph với time range cố định và bổ sung câu chuyện ngắn: change nào, xảy ra ở đâu, chỉ số nào thay đổi, bằng chứng nào hỗ trợ và điều gì chưa xác nhận. Notebook giữ fixed-range graphs và nội dung điều tra nhưng không tự giữ raw events/traces vô hạn. [Notebooks](https://docs.datadoghq.com/notebooks/).

Biên bản bàn giao:

```text
Dashboard/Notebook và owner:
Service/environment/region/version scope:
Metric query, unit và aggregation:
Change source và schema/integration:
Change/deployment ID, stage và outcome:
Event time, receipt delay nếu biết, timezone:
Overlay query và variables đã kiểm chứng:
Link tới pipeline/commit/change details:
Log/trace evidence và giới hạn coverage:
Nhận định, mức tin cậy và bước tiếp:
```

## 13. Duy trì dấu mốc như một nguồn dữ liệu vận hành

Đưa event/change publishing vào quy trình release và theo dõi lỗi gửi, schema drift, tag drift và độ trễ. Khi đổi CI/CD hoặc integration, kiểm tra lại một change lab từ nguồn tới graph trước khi coi timeline tiếp tục đầy đủ.

Giữ overlay mặc định gọn: một số loại changes liên quan tới service, links tới details và cách mở rộng khi cần. Khi mật độ thay đổi tăng, dùng thêm table/list thay vì làm mọi chart không còn đọc được.

Bài thực hành đạt mục tiêu khi người học xác định đúng thời điểm và phạm vi của một thay đổi, nhìn thấy nó trên graph, đi tới bằng chứng chi tiết và phân biệt được dấu hiệu tương quan với kết luận nguyên nhân. Khi đó, deployment/events trở thành ngữ cảnh có thể dùng để điều tra cùng metrics, logs và traces.