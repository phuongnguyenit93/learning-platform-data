# Phân tích phiên bản triển khai và thay đổi hiệu năng

Sau một deployment, độ trễ hoặc tỷ lệ lỗi có thể thay đổi. Phiên bản mới là một giả thuyết cần kiểm tra, nhưng thời điểm gần nhau chưa chứng minh nguyên nhân. Traffic, cache, autoscaling, cấu hình và phụ thuộc cũng có thể thay đổi cùng lúc.

Datadog APM cho phép đặt dữ liệu service/resource trong ngữ cảnh phiên bản và mốc triển khai khi instrumentation, tags và khả năng liên quan được cấu hình. Phân tích đúng cần biết phiên bản nào thực sự nhận request, nhóm nào có thể so sánh và bằng chứng nào giải thích cơ chế.

Bài học hướng dẫn đánh giá thay đổi hiệu năng từ danh tính version đến so nhóm, đọc traces và kiểm chứng sau hành động. Các số liệu là tình huống tổng hợp; không dùng chúng làm ngưỡng chung cho production.

## 1. Phiên bản phải nhận diện được artifact đã chạy

Một bộ ngữ cảnh minh họa:

```text
service:checkout-api
env:prod
version:release-42
```

Datadog sử dụng service/env/version trong cách gắn tag thống nhất để hỗ trợ tương quan. Cách đưa chúng vào tracer, logs và nguồn metrics phụ thuộc triển khai.

### 1.1. Version khác container ID

Container hoặc Pod mới có thể được tạo lại từ cùng artifact. Nếu mỗi lần restart có version ngẫu nhiên mới, dữ liệu bị chia theo vòng đời tài nguyên thay vì bản phát hành.

Giữ version có nghĩa với artifact/build và dùng metadata tài nguyên để phân biệt instance.

### 1.2. Nhãn phải có thể đối chiếu

Một hồ sơ có thể gồm:

| Nội dung | Mục đích |
| --- | --- |
| Service/env | Xác định workload và môi trường |
| Version | Danh tính bản phát hành |
| Artifact/image | Bản thực sự được triển khai |
| Commit/build reference | Tìm mã hoặc quy trình tạo artifact |
| Cấu hình liên quan | Biết có thay đổi runtime/feature flag nào không |
| Mốc rollout | Nối thay đổi với dữ liệu phục vụ |

Không dùng lại cùng một version cho nhiều artifact khác nhau nếu cần so sánh theo bản phát hành. Nếu nhãn không duy nhất, phải có một cơ chế phân biệt đủ tin cậy và giải thích rõ.

### 1.3. Khai báo không bằng hiệu lực

Biến version trong repository chưa chứng minh tracer đang gửi giá trị đó. Mở spans mới của các instance đại diện và xác nhận version thực tế, source cùng thời điểm.

Rollout chưa hoàn tất có thể làm hai version cùng chạy. Đó không tự là lỗi tagging.

## 2. Ghi đủ mốc thời gian triển khai

Có thể có nhiều mốc:

```text
Bắt đầu triển khai
  → tiến trình/Pod mới được tạo
  → đạt điều kiện sẵn sàng
  → bắt đầu nhận traffic
  → mở rộng tỷ lệ traffic
  → hoàn tất rollout
```

Mốc deploy start không tự là lúc mọi request chuyển sang code mới. Nếu v42 nhận traffic sau vài phút, so latency ngay tại mốc start có thể dẫn tới kết luận sai.

Sự kiện deploy, pipeline CI/CD hoặc metadata được tích hợp có thể cung cấp bối cảnh theo khả năng đang dùng. Một sự kiện chỉ hữu ích nếu có service/env/version và thời gian đúng.

### Không chỉ có deployment mã

Thay đổi feature flag, cấu hình timeout, số replica hoặc schema nguồn có thể ảnh hưởng mà version ứng dụng không đổi. Ghi các thay đổi đó bằng sự kiện/cơ chế quản lý phù hợp.

Không nhét mọi giá trị cấu hình hoặc bí mật vào tag chỉ để có bối cảnh. Chọn định danh thay đổi có chủ đích cùng nguồn tham chiếu được phép.

## 3. Chọn câu hỏi so sánh

Những câu hỏi cần tách:

| Câu hỏi | Dữ liệu cần |
| --- | --- |
| Người dùng có bị ảnh hưởng sau rollout không? | Traffic, lỗi, latency và kết quả phục vụ theo phạm vi |
| Phiên bản mới khác phiên bản cũ không? | Hai nhóm có version đúng, đủ mẫu và điều kiện so sánh |
| Khác biệt có phải do code/config mới không? | Bằng chứng về cơ chế, yếu tố đồng thời và kiểm chứng phù hợp |
| Có cần dừng/hoàn nguyên không? | Mức ảnh hưởng, ngưỡng hành động, rủi ro và kế hoạch vận hành |
| Một tối ưu có đạt mục tiêu không? | Đầu ra phục vụ cùng tài nguyên và chất lượng kết quả |

Một biểu đồ service tăng sau deploy trả lời một phần câu hỏi đầu. Nó chưa đủ trả lời câu hỏi nguyên nhân hoặc so sánh hiệu năng thuần của code.

## 4. Lập baseline phù hợp

Baseline nên có:

- Cùng service, môi trường và resource/operation.
- Cùng đơn vị và định nghĩa thành công/lỗi.
- Traffic cùng loại hoặc được phân nhóm để hiểu khác biệt.
- Một khoảng hoạt động đại diện, không chỉ thời gian yên tĩnh.
- Số mẫu và khả năng dữ liệu được giữ/đo.
- Những điều kiện như tài nguyên, phụ thuộc và tuổi tiến trình.

Một baseline từ ban đêm ít tải có thể không phù hợp để so một rollout giờ cao điểm. Một baseline của toàn service cũng có thể che endpoint quan trọng.

### Hai kiểu đối chiếu

**Trước–sau:** so giai đoạn trước và sau thay đổi. Dễ sử dụng nhưng chịu nhiều yếu tố thay đổi theo thời gian.

**Nhóm cũ–mới cùng lúc:** so các version cùng nhận traffic. Có thể giảm một số khác biệt theo thời gian nhưng vẫn cần kiểm tra cách traffic được phân phối.

Không mặc định nhóm canary ngẫu nhiên hoặc đại diện mọi người dùng. Routing có thể chọn theo region, tenant, loại request hoặc vị trí mạng.

## 5. Đọc traffic trước latency

Một bảng đầu tiên có thể gồm:

| Nhóm | Request trong khoảng | Version | Region | Ghi chú |
| --- | --- | --- | --- | --- |
| Cũ | 100.000 | `v41` | Nhiều region | Nhóm phục vụ phần lớn traffic |
| Mới | 1.000 | `v42` | Một region | Canary có phạm vi hẹp |

So hai p99 mà bỏ bảng này dễ dẫn tới diễn giải quá chắc. Nhóm mới có thể khác vị trí và số mẫu.

Kiểm tra:

- Mỗi nhóm thực sự có traffic không?
- Tỷ lệ phân phối có thay đổi trong cửa sổ không?
- Resource/route có cùng composition không?
- Có nhóm request hoặc phiên bản bị thiếu metadata không?
- Lỗi/hủy request có được ghi trong nguồn latency theo hợp đồng không?

Nếu nhóm mới ít dữ liệu, có thể cần quan sát thêm trong phạm vi vận hành cho phép. Không tự mở rộng traffic chỉ để có nhiều mẫu khi đã có mức ảnh hưởng cần hành động.

## 6. Xem nhiều đại lượng cùng nhau

| Nhóm dữ liệu | Câu hỏi |
| --- | --- |
| Traffic/throughput | Mức hoạt động có tương đương và hệ thống có còn phục vụ không? |
| Lỗi và timeout | Kết quả thất bại có tăng, theo đơn vị nào? |
| Average/median | Trường hợp trung tâm có đổi không? |
| p95/p99 hoặc phân bố phù hợp | Phần đuôi có suy giảm không? |
| Kết quả nghiệp vụ | Có hoàn tất công việc cần thiết không? |
| Tài nguyên/pool/queue | Thay đổi tài nguyên hoặc thời gian chờ có giải thích được không? |
| Sức khỏe telemetry | Dữ liệu có bị mất, đổi schema hoặc thay lựa chọn không? |

Latency giảm có thể do fail-fast khiến request lỗi sớm. Error rate giảm có thể vì traffic quan trọng không còn được nhận. CPU thấp hơn có thể vì ít công việc được hoàn tất.

Một cải thiện cần được đánh giá theo mục tiêu, không chỉ một đường đi xuống.

### Tỷ lệ lỗi đúng mẫu số

Nếu so từng version, tử số lỗi và mẫu số tổng phải cùng version, service/env, loại thao tác và cửa sổ.

Lỗi v42 chia traffic mọi version có thể làm mức lỗi v42 bị pha loãng. Trung bình các tỷ lệ giữa hai nhóm có số request khác nhau cũng không tự là tỷ lệ toàn tập.

### Percentile cần cách gộp đúng

Không lấy trung bình p95 của hosts hoặc các phút để suy p95 toàn version. Dùng nguồn phân bố và phép tổng hợp thích hợp.

## 7. Ví dụ composition làm average tăng dù từng nhóm nhanh hơn

Giả sử cùng resource có hai loại request đã được phân loại hợp lệ:

| Loại request | Duration trung bình v41 | Tỷ trọng v41 | Duration trung bình v42 | Tỷ trọng v42 |
| --- | --- | --- | --- | --- |
| Nhỏ | 100 ms | 90% | 80 ms | 50% |
| Lớn | 1.000 ms | 10% | 800 ms | 50% |

Average toàn nhóm v41:

```text
0,9 × 100 + 0,1 × 1000 = 190 ms
```

Average toàn nhóm v42:

```text
0,5 × 80 + 0,5 × 800 = 440 ms
```

Cả loại nhỏ và lớn đều nhanh hơn ở v42, nhưng average tổng tăng vì tỷ trọng loại lớn cao hơn nhiều.

### Bài học

Không kết luận regression chỉ từ average chung. Cần xem composition và so từng nhóm có nghĩa.

Bảng dùng average có trọng số; không áp cùng phép tính cho percentile. Nếu cần p95 chung của các loại, phải dùng dữ liệu phân bố phù hợp.

Đây cũng không phải lý do để bỏ qua tác động thực tế: người dùng hiện đang gặp latency tổng lớn hơn. Chỉ là nguyên nhân có thể nằm ở phân phối workload chứ chưa chắc code mỗi loại chậm đi.

## 8. Thu hẹp theo resource, version và nơi triển khai

```mermaid
flowchart TD
    D[Mốc rollout và danh tính version] --> S[Service/env và tập dữ liệu]
    S --> R[Resource/operation quan trọng]
    R --> V[Nhóm version cũ và mới]
    V --> C[So composition, traffic và tài nguyên]
    C --> T[Trace/log/profile đại diện]
    T --> H[Giả thuyết cùng phép kiểm chứng]
```

### Resource

Ưu tiên endpoint quan trọng, có mức thay đổi hoặc vi phạm mục tiêu. Một route báo cáo vốn chậm không nên tự lấn át checkout chỉ vì raw p95 lớn hơn.

### Region/cluster/instance

Nếu v42 chỉ ở một region, cần so với v41 cùng region khi có và ghi giới hạn. Một phụ thuộc hoặc chính sách mạng vùng có thể làm khác latency.

### Loại công việc

Route chuẩn hóa, workflow class hoặc nhóm kích thước được phép có thể giúp đối chiếu. Không thu payload đầy đủ hoặc ID cá nhân chỉ để chia nhỏ mọi trường hợp.

### Thời gian

So trong những cửa sổ phản ánh giai đoạn rollout. Một cửa sổ gồm cả lúc chỉ có v41 và lúc đã thay hết bằng v42 không tương đương một thí nghiệm cũ–mới chạy song song.

## 9. Warm-up, cache và autoscaling

### 9.1. Tuổi tiến trình

JVM/runtime có thể nạp lớp, biên dịch, khởi tạo kết nối hoặc cache sau startup. Phiên bản mới vừa khởi động có điều kiện khác instance cũ đã chạy lâu.

Phân biệt giai đoạn mới nhận traffic và trạng thái ổn định. Nếu warm-up gây ảnh hưởng người dùng, đó vẫn là vấn đề cần quản lý trong rollout, dù code steady-state có thể nhanh hơn.

### 9.2. Cache

Cold cache có thể tăng lời gọi database/phụ thuộc. Cache được làm nóng có thể làm một lượt benchmark trông tốt hơn nhưng chưa đại diện lần triển khai mới.

Đọc cache hit/miss theo nguồn hỗ trợ, số lời gọi và traces. Không kết luận từ CPU hoặc latency tổng riêng lẻ.

### 9.3. Số replica và tài nguyên

Một version có nhiều replica hoặc CPU limit cao hơn có thể có latency tốt hơn nhưng dùng nhiều tài nguyên hơn. Một version mới chạy ở quota thấp có thể bị hạn chế dù logic không đổi.

So công suất, mức sử dụng, queue và throughput. CPU trung bình mỗi instance giảm sau scale out không tự chứng minh mỗi request hiệu quả hơn.

## 10. Chọn traces đại diện để giải thích khác biệt

Có thể chọn:

| Trường hợp | Mục tiêu |
| --- | --- |
| v41 bình thường cùng resource | Mốc cấu trúc thực thi |
| v42 bình thường | Xem cấu trúc có đổi ngoài trường hợp chậm không |
| v42 chậm hoặc lỗi | Định vị thao tác liên quan triệu chứng |
| Nhóm region/workflow khác | Kiểm tra phạm vi giả thuyết |

Tập trace tìm được chịu chính sách tiếp nhận/lưu giữ. Dùng metrics/thống kê thích hợp để đo mức phổ biến, traces để kiểm tra cơ chế của trường hợp đã quan sát.

### Những dấu hiệu cần đọc

- Số lời gọi phụ thuộc tăng hoặc tạo N+1.
- Retry/timeout khác trước.
- Một đoạn xử lý nội bộ dài hơn.
- Thay resource/operation làm nhóm thống kê đổi.
- Đường song song chuyển thành nối tiếp.
- Thời gian chờ pool/queue nếu có dữ liệu.

Không cộng mọi spans để so latency; có lồng nhau và song song. Một khoảng trống child spans không tự là CPU time.

## 11. Nối logs, profiles và mã đã triển khai

### Logs

Logs tương quan có thể giải thích lỗi cấu hình, fallback, retry hoặc trạng thái nghiệp vụ. Xác nhận trace/span context hợp lệ, không tự coi request ID là trace ID.

Một thông báo mới có thể do đổi logging, không tự là lỗi mới. Count log cũng có thể tăng do mỗi request ghi nhiều dòng hơn.

### Profiles

Nếu nghi CPU/allocation/khóa trong tiến trình và runtime hỗ trợ, so profiles cùng service/version cùng điều kiện. Profile CPU không giải thích mọi thời gian chờ mạng.

### Source code

Mở đúng commit/artifact của version, không chỉ nhánh mặc định hiện tại. Stack line có thể khác giữa các commit.

### Cấu hình hiệu lực

Code có thể có giá trị mặc định bị environment hoặc feature flag ghi đè. Tìm cấu hình runtime liên quan trước khi quy hành vi cho một dòng code.

Không đưa giá trị bí mật vào tag hoặc báo cáo để chứng minh cấu hình. Dùng tham chiếu hoặc giá trị phân loại được phép.

## 12. Thay đổi telemetry cũng có thể làm biểu đồ đổi

Một deployment có thể đồng thời nâng tracer hoặc sửa schema. Cần kiểm tra:

| Thay đổi | Ảnh hưởng có thể có |
| --- | --- |
| Service/resource naming | Dữ liệu tách/gộp sang nhóm khác |
| Ranh giới span | Duration không còn đo cùng khoảng |
| Error classification | Tỷ lệ lỗi đổi dù kết quả nghiệp vụ không đổi tương ứng |
| Sampling/lưu giữ | Tập trace chi tiết khác tính đại diện |
| Tags/metadata | Nhóm version/region thiếu hoặc mâu thuẫn |
| Khả năng thu thập | Nguồn mới có thêm/thiếu spans |

Kiểm chứng bằng thao tác biết trước và định nghĩa của nguồn. Một metric thay đổi vì instrumentation không nên được đọc như một regression nghiệp vụ mà không phân loại.

### Không đồng nhất thống kê và trace list

APM metrics, dữ liệu spans tiếp nhận và traces còn tìm được có thể qua các giai đoạn khác nhau. Nếu count không khớp, đối chiếu nguồn và semantics trước khi kết luận mất request.

## 13. Từ tương quan tới giả thuyết có thể kiểm tra

Quan sát:

```text
Sau khi v42 nhận traffic, p95 checkout tăng trong một nhóm region.
```

Giả thuyết:

```text
Cấu hình retry mới làm một số lần gọi payment bị thực hiện nối tiếp,
kéo dài request checkout.
```

Bằng chứng cần thêm:

- v42 có cấu hình thay đổi đó trong runtime.
- Traces đại diện thể hiện các attempts nối tiếp.
- Logs xác nhận timeout/lý do retry phù hợp.
- Phạm vi resource/region có mẫu tương ứng.
- Sau thay đổi kiểm soát hoặc khôi phục, các tín hiệu giảm trong điều kiện đủ tương đương.

Ngay cả rollback cùng phục hồi cũng cần xem yếu tố đồng thời: traffic có giảm, phụ thuộc có hồi phục hoặc routing có đổi không?

Mức chắc chắn của kết luận phải phù hợp bằng chứng. Không cần giả vờ có một thí nghiệm hoàn hảo khi chỉ có dữ liệu quan sát.

## 14. Đặt tiêu chí hành động trước khi mở rộng rollout

Một kế hoạch có thể ghi:

| Phần | Nội dung |
| --- | --- |
| Phạm vi | Service/env/resource và nhóm canary |
| Điều kiện dữ liệu | Version đúng, có traffic và nguồn telemetry khỏe |
| Chỉ số | Latency, lỗi, kết quả và tài nguyên liên quan |
| Mục tiêu | Ngưỡng/mức suy giảm chấp nhận theo hệ thống |
| Khoảng quan sát | Đủ chu kỳ và hoạt động đại diện |
| Tiêu chí dừng | Tác động vượt giới hạn hoặc mất bằng chứng cần thiết |
| Người quyết định | Chủ service và đường vận hành |
| Kiểm chứng phục hồi | Dữ liệu mới sau hành động, cùng scope phù hợp |

Các giá trị cụ thể phải theo mục tiêu và yêu cầu vận hành. Không lấy một ví dụ p95 trong bài làm ngưỡng cho mọi endpoint.

Trong ca ảnh hưởng rõ, hành động giảm tác động có thể cần trước khi phân tích nguyên nhân hoàn tất. Ghi những điều còn chưa chắc và tiếp tục kiểm chứng sau khi hệ thống ổn định theo quy trình.

## 15. Kiểm chứng sau tối ưu hoặc hoàn nguyên

1. Ghi version/config và mốc traffic thực tế.
2. Xác nhận có đủ request mới trong các nhóm cần so.
3. So lỗi, latency và kết quả phục vụ, không chỉ một chỉ số.
4. Kiểm tra tài nguyên/công suất và composition.
5. Mở traces mới để xem cơ chế nghi ngờ đã thay đổi chưa.
6. Đọc dữ liệu thiếu hoặc lựa chọn dữ liệu nếu kết quả rỗng.
7. Theo dõi đủ chu kỳ liên quan và ghi tác động phụ.

Một version không còn error spans vì nó không nhận traffic không phải bằng chứng code đã khỏe. Một cải thiện latency dùng thêm tài nguyên hoặc thay chất lượng kết quả cần được trình bày như một đánh đổi có chủ đích.

## 16. Một báo cáo so sánh có thể đánh giá

Có thể dùng cấu trúc:

```text
Phạm vi: service/env/resource, version, region và thời gian
Danh tính: artifact/commit cùng cấu hình liên quan đã xác nhận
Traffic: số lượng và composition, điểm chưa tương đương
Thống kê: latency, lỗi, kết quả, tài nguyên và nguồn tính
Traces/logs/profiles: những trường hợp kiểm tra cơ chế
Thay đổi đồng thời: deploy, flag, scale hoặc dependency
Kết luận: quan sát nào được ủng hộ và mức chắc chắn
Hành động: phạm vi cùng kết quả kiểm chứng sau đó
Giới hạn: số mẫu, sampling, dữ liệu thiếu hoặc khác biệt điều kiện
```

Ví dụ kết luận có giới hạn:

> Trong nhóm checkout cùng region và workflow được chọn, v42 có retry payment nhiều hơn trong các traces quan sát được. Cấu hình runtime và logs phù hợp giả thuyết timeout mới. Sau khi khôi phục cấu hình, latency và tỷ lệ lỗi giảm khi traffic còn tương đương. Chưa đủ bằng chứng khái quát mọi region vì canary chỉ chạy ở một vùng.

Không biến phạm vi đã thử thành kết luận toàn fleet nếu dữ liệu chưa bao phủ.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Deploy gần sự cố nên chắc chắn là nguyên nhân | Bỏ yếu tố đồng thời | Kiểm tra phạm vi và cơ chế |
| Version chứa Pod ID/ngẫu nhiên | Phân mảnh bản phát hành | Danh tính artifact ổn định |
| So p99 mà bỏ số mẫu | Chắc chắn quá mức với traffic thấp | Đặt count cạnh thống kê |
| So average chung mà bỏ composition | Có thể đảo nghĩa kết quả | So các nhóm có nghĩa và trọng số |
| Lỗi version mới chia tổng traffic | Pha loãng tỷ lệ nhóm mới | Tử số/mẫu số cùng version/scope |
| Chỉ xem latency success | Bỏ timeout hoặc lỗi kết thúc sớm | Xem outcome và phạm vi đo |
| CPU mỗi instance giảm được coi là hiệu quả tăng | Bỏ số replica/công suất | So tổng tài nguyên và lượng việc |
| Không kiểm tra tracer/schema thay đổi | Nhầm telemetry đổi với hiệu năng đổi | Kiểm chứng hợp đồng đo |
| Rollback xong biểu đồ giảm là đủ | Bỏ thay traffic/phụ thuộc | Kiểm chứng sau hành động với bối cảnh |

## 18. Bài thực hành so sánh hai phiên bản

Trong môi trường lab hoặc dữ liệu được phép:

1. Xác định service/env, artifact và version của hai nhóm.
2. Ghi các mốc tạo tài nguyên, sẵn sàng và nhận traffic.
3. Chọn resource/operation cùng baseline có nghĩa.
4. Đối chiếu số request, composition và công suất.
5. Xem latency, lỗi và kết quả phục vụ theo cùng scope.
6. Thử một bảng composition như ví dụ để phân biệt tổng và từng nhóm.
7. Mở traces đại diện cũ/mới, kiểm tra một cơ chế cụ thể.
8. Đối chiếu logs/profile/config hoặc source đúng phiên bản khi cần.
9. Viết tiêu chí dừng/mở rộng và cách kiểm chứng sau thay đổi.
10. Báo cáo kết luận cùng số mẫu và những điều chưa tương đương.

Bài học hoàn tất khi người học đánh giá được thay đổi hiệu năng của một deployment bằng dữ liệu có phạm vi và điều kiện rõ. Datadog APM cung cấp ngữ cảnh version cùng đường thực thi để kiểm tra giả thuyết; việc hiểu traffic, thời gian, tài nguyên và định nghĩa đo giữ kết luận tránh nhầm tương quan với nguyên nhân.