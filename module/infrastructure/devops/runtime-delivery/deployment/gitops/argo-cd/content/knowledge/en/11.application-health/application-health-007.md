# Kiểm thử quy tắc health tùy chỉnh và tránh báo khỏe sai

## Mục tiêu bài học

Sau bài này, bạn có thể xây dựng bộ tình huống kiểm thử cho Lua health check, phát hiện Ready cũ không thuộc generation hiện tại và kiểm chứng trạng thái lỗi/thiếu dữ liệu. Bạn cũng sẽ phân biệt test fixture với bằng chứng rule đang được cài và hoạt động đúng trên Argo CD.

Bài thuộc chương **Sức khỏe ứng dụng** của module `DEVOPS_ARGO_CD`. Ví dụ dùng kind giả định để làm rõ hợp đồng và test; nó không phải CRD có sẵn hoặc health check dùng chung cho mọi operator.

## 1. Bắt đầu từ những trường hợp tuyệt đối không được báo Healthy

Một health check có thể chạy không lỗi nhưng trả kết quả sai. Trường hợp nguy hiểm là báo Healthy khi controller chưa xử lý spec mới hoặc resource đã có điều kiện thất bại.

Ví dụ:

```text
metadata.generation = 8
status.observedGeneration = 7
Ready=True vẫn mô tả generation 7
→ Chưa có bằng chứng generation 8 đã khỏe
```

Nếu script chỉ tìm bất kỳ Ready=True rồi trả ngay, một pipeline có thể đi tiếp quá sớm. Test tốt phải chủ động tạo những tình huống dễ bị báo khỏe sai, thay vì chỉ đưa một resource Healthy vào và kiểm tra script trả Healthy.

Tài liệu Argo CD khuyến nghị hiểu hợp đồng status của controller và xét observedGeneration nếu API sử dụng field đó đúng. [Custom Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#custom-health-checks).

## 2. Viết hợp đồng trước khi viết Lua

Với kind giả định `demo.example.com/Widget`, bài đặt một hợp đồng riêng:

| Dữ liệu | Ý nghĩa trong ví dụ |
| --- | --- |
| metadata.generation | Thế hệ spec đang được yêu cầu |
| status.observedGeneration | Thế hệ mà controller đã xử lý để ghi status |
| conditions[].observedGeneration | Thế hệ mà condition đó mô tả |
| Ready=True hiện tại | Điều kiện sẵn sàng do controller xác nhận |
| Failed=True hiện tại | Thất bại theo hợp đồng ví dụ |
| Reconciling=True hiện tại | Controller còn xử lý, chưa chấp nhận Healthy |
| Suspended=True hiện tại | Controller xác nhận trạng thái tạm dừng |

Bài yêu cầu generation là số, conditions có status dạng chuỗi Kubernetes như `"True"`, và các condition type được dùng có ý nghĩa như bảng. Operator thật có thể dùng schema hoặc semantics khác; phải thay hợp đồng và test tương ứng.

Không suy rằng Ready=False luôn là lỗi vĩnh viễn. Trong hợp đồng bài này, chưa Ready mà không có Failed=True được xem là còn chờ. Nếu API thật phân biệt lỗi bằng reason/phase khác, cần đưa bằng chứng đó vào quyết định.

## 3. Chọn thứ tự quyết định rõ ràng

Một cây quyết định minh họa:

```mermaid
flowchart TD
    D[Đang xóa?] -->|Có| P[Progressing]
    D -->|Không| G[Generation/status hiện tại hợp lệ?]
    G -->|Không| P
    G -->|Có| F[Failed=True hiện tại?]
    F -->|Có| E[Degraded]
    F -->|Không| S[Suspended=True hiện tại?]
    S -->|Có| U[Suspended]
    S -->|Không| R[Reconciling=True hiện tại?]
    R -->|Có| P
    R -->|Không| H[Đúng một Ready=True hiện tại?]
    H -->|Có| O[Healthy]
    H -->|Không| P
```

Quyết định không dựa vào condition nào đứng trước trong list. Nếu Ready=True và Failed=True cùng tồn tại cho thế hệ hiện tại, ví dụ ưu tiên lỗi. Nếu controller còn Reconciling, không dùng một Ready=True có thể mâu thuẫn để báo hoàn tất.

Đây là chính sách của bài để minh họa kiểm thử, không thay cho hợp đồng của mọi controller. Với một API cho phép Ready=True trong khi một phần đang reconcile mà dịch vụ vẫn đủ điều kiện release, nhóm có thể cần tiêu chí khác và test chứng minh khác biệt đó.

## 4. Thiết kế ma trận fixture trước khi tối ưu script

| Nhóm tình huống | Kết quả theo hợp đồng bài |
| --- | --- |
| Resource mới chưa có status | Progressing |
| observedGeneration cũ | Progressing |
| Top-level generation khớp nhưng Ready condition cũ | Progressing |
| Ready=True hiện tại, không có điều kiện chặn | Healthy |
| Failed=True hiện tại, kể cả có Ready=True | Degraded |
| Reconciling=True hiện tại | Progressing |
| Suspended=True hiện tại | Suspended |
| Ready=False, Unknown hoặc thiếu Ready | Progressing |
| Ready có boolean true thay vì chuỗi | Không được Healthy |
| Thiếu/malformed metadata hoặc status | Không được crash hoặc báo Healthy |
| Đang có deletionTimestamp | Không được Healthy |
| Đảo thứ tự conditions | Kết quả không đổi |
| Trùng condition Ready hiện tại | Không tự chọn một bản để báo Healthy |

Các test này kiểm tra ranh giới ý nghĩa. Không cần test mọi dòng code riêng lẻ, nhưng mỗi điều kiện để chấp nhận Healthy phải có trường hợp bị vi phạm.

Nếu hợp đồng có status.suspend, phase hoặc reason khác, thêm tình huống theo API thực tế. Tránh mở rộng script sang nhiều kiểu resource bằng phỏng đoán mà không có fixture tương ứng.

## 5. Lua minh họa dùng giá trị mặc định còn chờ

File `health.lua` cho Widget giả định:

```lua
local hs = {
  status = "Progressing",
  message = "Waiting for current Ready condition"
}

if type(obj.metadata) ~= "table" then
  return hs
end
if obj.metadata.deletionTimestamp ~= nil then
  hs.message = "Resource is terminating"
  return hs
end

local generation = obj.metadata.generation
if type(generation) ~= "number" or type(obj.status) ~= "table" then
  hs.message = "Waiting for current generation"
  return hs
end
if type(obj.status.observedGeneration) ~= "number" or
   obj.status.observedGeneration ~= generation then
  hs.message = "Waiting for current generation"
  return hs
end
if type(obj.status.conditions) ~= "table" then
  return hs
end

local readyCount = 0
local ready = false
local failed = false
local suspended = false
local reconciling = false

for _, condition in ipairs(obj.status.conditions) do
  if type(condition) == "table" and
     type(condition.observedGeneration) == "number" and
     condition.observedGeneration == generation then
    if condition.type == "Ready" then
      readyCount = readyCount + 1
      ready = condition.status == "True"
    elseif condition.type == "Failed" and condition.status == "True" then
      failed = true
    elseif condition.type == "Suspended" and condition.status == "True" then
      suspended = true
    elseif condition.type == "Reconciling" and condition.status == "True" then
      reconciling = true
    end
  end
end

if failed then
  hs.status = "Degraded"
  hs.message = "Current generation has Failed=True"
elseif suspended then
  hs.status = "Suspended"
  hs.message = "Current generation is suspended"
elseif reconciling then
  hs.message = "Current generation is reconciling"
elseif readyCount == 1 and ready then
  hs.status = "Healthy"
  hs.message = "Current generation is ready"
end

return hs
```

Script không mặc định Healthy khi không tìm thấy lỗi. Nó chỉ trả Healthy khi có bằng chứng dương tính đủ điều kiện. Các message cố định trong bài giúp test rõ nhánh; với API thật, có thể bổ sung reason/message đã được kiểm soát và tránh lộ dữ liệu nhạy cảm.

Ví dụ chủ động chặt chẽ với kiểu dữ liệu và generation theo hợp đồng giả định. Không thêm ép kiểu rộng để một fixture malformed cũng trông hợp lệ; cần quyết định rõ schema nào được hỗ trợ.

## 6. Tổ chức test theo cấu trúc của Argo CD

Trong một checkout source Argo CD dành cho kiểm thử, cấu trúc minh họa:

```text
resource_customizations/
└── demo.example.com/
    └── Widget/
        ├── health.lua
        ├── health_test.yaml
        └── testdata/
            ├── healthy.yaml
            ├── stale-ready.yaml
            ├── failed-with-ready.yaml
            └── no-status.yaml
```

Đây là workspace kiểm thử của Argo CD, không phải thư mục manifest ứng dụng đang được một Application sync. Không đưa testdata vào nguồn triển khai rồi apply như các resource thật.

Argo CD cung cấp test harness đọc health.lua, fixture và kết quả kỳ vọng. Ví dụ bundled của Rollout cho thấy các trường hợp status/generation và trạng thái khác nhau được khai báo thành test riêng. [Ví dụ health_test.yaml](https://github.com/argoproj/argo-cd/blob/v3.6.3/resource_customizations/argoproj.io/Rollout/health_test.yaml).

Với rule thực tế, lấy fixture từ cluster có controller thật và giữ đầy đủ status cần thiết. Chỉ ẩn/thay dữ liệu nhạy cảm theo cách không thay ý nghĩa logic; ghi nguồn phiên bản controller và tình huống đã quan sát.

## 7. Bốn fixture đầy đủ cho luồng cơ bản của ví dụ

File `testdata/healthy.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 8
```

File `testdata/stale-ready.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 7
```

Fixture thứ hai chủ động giữ top-level observedGeneration hiện tại nhưng Ready cũ. Nó kiểm tra script không chỉ xét một dấu mốc rồi tin mọi condition bên dưới đều mới.

File `testdata/failed-with-ready.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 8
    - type: Failed
      status: "True"
      observedGeneration: 8
```

File `testdata/no-status.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
```

Đây là các fixture tổng hợp dành riêng cho hợp đồng bài, không phải dữ liệu chứng minh một operator có thật. Chúng không yêu cầu cài CRD hoặc chạy controller để test hàm Lua bằng harness.

## 8. Khai báo cả status và message kỳ vọng

File `health_test.yaml`:

```yaml
tests:
  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Current generation is ready
  - inputPath: testdata/stale-ready.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current Ready condition
  - inputPath: testdata/failed-with-ready.yaml
    healthStatus:
      status: Degraded
      message: Current generation has Failed=True
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation
```

Status là phần chính của quyết định; message giúp người vận hành hiểu đang chờ generation, Ready hay gặp Failed. Test message làm thay đổi cách giải thích cũng được review.

Bốn test trên mới là bộ tối thiểu có file cụ thể trong bài. Để áp dụng rule thực tế, mở rộng theo ma trận: top-level generation cũ, Reconciling/Suspended, Ready=False/Unknown, kiểu dữ liệu sai, deletion và condition trùng.

Không ghi rằng “đã có mọi test lỗi” chỉ vì harness báo bốn case đều đạt. Cần biết mỗi case đang phủ ranh giới nào và những điều chưa được kiểm chứng.

## 9. Chạy harness tại đúng checkout và kiểm tra test thật sự được chọn

Từ root checkout source Argo CD đã chọn đúng phiên bản, dùng môi trường Go và dependency theo yêu cầu repository:

```bash
go test -v ./util/lua/
```

Đây là lệnh được hướng dẫn để kiểm thử các custom health checks trong source Argo CD. Nó không phải lệnh chạy từ thư mục repository ứng dụng bất kỳ. [Testing custom health checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#way-2-contribute-a-custom-health-check).

Ở mốc v3.6.3, harness TestLuaHealthScript đọc thư mục customizations và so kết quả với health_test.yaml. Có thể dùng bộ lọc Go test phù hợp nếu muốn tập trung, nhưng phải kiểm tra output có subtest của demo.example.com/Widget và đúng bốn fixture. [Test harness v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/util/lua/health_test.go).

Một lệnh thành công mà báo không có test phù hợp không chứng minh rule đạt. Cũng không chấp nhận test đang đọc một health.lua bundled khác với script bạn định đưa vào argocd-cm.

Lưu phiên bản source, script và kết quả test để người review tái hiện. Bài mô tả quy trình; việc tạo tài liệu này không đồng nghĩa đã chạy các test trên một controller của bạn.

## 10. Kiểm tra sandbox runtime riêng với test fixture

Một khác biệt quan trọng ở harness minh họa v3.6.3: VM trong test fixture được khởi tạo với UseOpenLibs=true. Trong runtime Argo CD, khả năng mở thư viện phụ thuộc cấu hình và mặc định không giống một môi trường Lua tùy ý.

Vì vậy, test đạt trong harness chưa tự chứng minh script không phụ thuộc một thư viện bị tắt khi cài vào hệ thống. Nếu script dùng thư viện bổ sung, cần kiểm thử điều kiện VM tương đương hoặc xác minh ở môi trường Argo CD thử nghiệm. [Lua runtime và health overrides](https://github.com/argoproj/argo-cd/blob/v3.6.3/util/lua/lua.go).

Ví dụ bài chỉ dùng các thao tác cơ bản như type, ipairs và truy cập field. Không cần gọi shell, mạng hoặc đồng hồ để tính health.

Chỉ chạy một Lua interpreter trên laptop cũng không xác nhận cách Argo CD truyền obj, validate kết quả hoặc chọn script. Khi test lệch runtime, đọc khác biệt cụ thể thay vì mở thư viện rộng để làm mất lỗi chưa hiểu.

## 11. Test khả năng chống báo khỏe sai bằng biến thể nhỏ

Từ fixture Healthy, thay đúng một điều kiện mỗi lượt:

| Biến thể | Điều muốn chứng minh |
| --- | --- |
| generation tăng, status chưa đổi | Ready cũ không được chấp nhận |
| Chỉ condition Ready còn generation cũ | Top-level status mới chưa đủ |
| Ready status thành boolean true | Không nhầm dữ liệu sai schema với chuỗi True |
| Thêm Failed=True hiện tại | Lỗi thắng một Ready mâu thuẫn |
| Thêm Reconciling=True hiện tại | Không báo hoàn tất khi còn xử lý theo hợp đồng |
| Đảo vị trí Ready/Failed | Không phụ thuộc thứ tự list |
| Nhân đôi Ready hiện tại | Không chọn tùy tiện một condition trùng |
| Thêm deletionTimestamp | Tình trạng xóa không thành Healthy |

Một cách kiểm chứng test có giá trị là thử bỏ điều kiện generation hoặc đổi mặc định thành Healthy trong một bản thử riêng rồi xác nhận test âm tính bắt được lỗi. Không đưa phiên bản cố tình sai vào cấu hình triển khai.

Test nên bảo vệ yêu cầu, không chỉ sao lại từng nhánh implementation. Nếu script và expected đều được suy từ cùng một giả định sai về operator, nhiều test vẫn có thể cùng sai; cần hợp đồng/controller và fixture thật làm đối chứng.

## 12. Kiểm thử chuyển trạng thái theo thời gian

Fixture độc lập kiểm tra snapshot. Một chuỗi trạng thái còn giúp thấy lần triển khai mới không được giữ Healthy từ bản trước:

```text
Generation 8: Ready hiện tại                    → Healthy
Spec đổi sang generation 9, status còn ở 8      → Progressing
Generation 9 đang reconcile                    → Progressing
Generation 9 có Failed=True                    → Degraded
Generation 9 được xử lý lại và Ready phù hợp    → Healthy
```

Thứ tự này là tình huống bài để xây test, không phải khẳng định mọi controller tự retry hoặc hồi phục theo cùng cách. API thật có thể có condition/phase khác cần phản ánh.

Kiểm tra cả trường hợp lỗi cũ còn trong status nhưng condition hiện tại đã thay. Không để một condition cũ mãi chặn hồi phục nếu hợp đồng nói nó không còn hiệu lực; cũng không bỏ qua lỗi hiện tại vì condition Ready cũ xuất hiện trước.

Nếu controller không cung cấp dữ liệu đủ phân biệt thế hệ, health script không tự truy vấn mọi tài nguyên con để bù. Cần cải thiện hợp đồng status hoặc nêu rõ giới hạn tín hiệu mà rule có thể xác nhận.

## 13. Cài đúng rule và xác minh bên nhận cấu hình

Với kind giả định của bài, key cấu hình có dạng:

```yaml
data:
  resource.customizations.health.demo.example.com_Widget: |
    # Nội dung health.lua đã được kiểm thử
```

Comment là chỗ minh họa, không phải một script đầy đủ để apply. Khi cài thật, nội dung phải chính xác là phiên bản đã review/test; giữ mọi cấu hình argocd-cm hiện có và sửa tại nguồn sở hữu như Helm values, Operator hoặc Git self-management.

Kiểm tra group/kind, case và pattern. Không dùng một wildcard toàn bộ API group nếu test chỉ chứng minh logic của một kind. Cũng xác minh có customization khác hoặc bundled check nào đang được chọn/thay thế.

Không cần cài CRD Widget giả vào môi trường thật để hoàn thành bài fixture. Đối với kiểm tra tích hợp, dùng CR/operator có thật trong lab, hợp đồng đúng và rule được thiết kế riêng cho nó.

## 14. Kiểm tra tích hợp trên Application thử nghiệm

Sau khi rule thật được cài trong môi trường kiểm tra đã chuẩn bị, dùng Application/resource có thật để quan sát:

```bash
argocd app get health-rule-lab --refresh
argocd app get health-rule-lab -o tree=detailed
argocd app get health-rule-lab --show-operation
```

Đọc cả live resource với status/conditions và log lỗi health nếu có. Kiểm tra những điểm không thuộc phạm vi fixture đơn thuần:

- Rule chính xác đã được nạp/chọn cho resource chưa?
- Snapshot runtime có đúng schema và kiểu dữ liệu đã test không?
- Thay đổi spec có làm health chờ generation mới như thiết kế không?
- Resource có tham gia tổng hợp Application hay bị ignore/hook/ngoại lệ liên quan?
- Một resource khác có đang quyết định trạng thái tổng thể không?

Raw Lua trả Healthy chưa chắc đồng nghĩa lớp health engine cuối cùng giữ nguyên kết quả trong mọi tình huống, ví dụ xử lý resource đang xóa. Đọc message và cơ chế phiên bản thật để giải thích kết quả cuối.

Không sửa status thủ công trên CR production để tạo fixture. Quan sát một luồng lab được kiểm soát hoặc dùng dữ liệu thu thập đã bảo vệ.

## 15. Health đạt vẫn cần một giới hạn kết luận

Một test suite đạt cho biết script cho kết quả kỳ vọng trên những đầu vào đã kiểm tra. Nó chưa chứng minh controller luôn cập nhật status đúng, ứng dụng phục vụ request hoặc mọi dữ liệu đã an toàn.

Báo cáo thay đổi nên nêu:

```text
Hợp đồng API và phiên bản controller được hỗ trợ
Điều kiện cần để báo Healthy và các trạng thái còn lại
Fixture thật/tổng hợp, nguồn và những ca âm tính đã kiểm tra
Kết quả harness và điều kiện sandbox/runtime
Phạm vi group/kind của cấu hình được cài
Bằng chứng tích hợp và giới hạn còn lại
Cách khôi phục customization cũ nếu tín hiệu sai
```

Khi nâng operator/CRD/Argo CD, chạy lại fixture và xem schema/semantics có đổi không. Một field được rename hoặc manager đổi cách ghi observedGeneration có thể làm rule cũ chờ mãi hoặc báo khỏe sai.

Không giải quyết một test đỏ bằng cách đổi expected thành Healthy chỉ vì muốn pipeline đi tiếp. Hỏi lại dữ liệu nào chứng minh resource đã đạt hợp đồng và thêm bằng chứng cần thiết.

## 16. Tự kiểm tra

Một rule trả Healthy ngay khi gặp condition Ready=True. Test duy nhất dùng generation 1 với Ready=True. Khi spec lên generation 2, controller còn ghi status cũ nhưng pipeline đã nhận Healthy. Một người đề nghị thêm default Healthy để tránh lỗi khi status chưa có.

Hãy đề xuất:

1. Hợp đồng generation/conditions nào phải được xác minh với controller?
2. Những fixture âm tính nào bắt được lỗi Ready cũ và thiếu status?
3. Vì sao thứ tự conditions không nên quyết định nguồn lỗi hay Ready thắng?
4. Harness đạt còn cần kiểm tra sandbox/cấu hình runtime nào?
5. Bằng chứng tích hợp và kiểm tra chức năng nào còn cần trước khi dùng health làm cổng release?

Hoàn thành bài khi bạn chứng minh được **rule chấp nhận Healthy chỉ với dữ liệu đủ điều kiện, từ chối những tình huống chưa rõ/lỗi và hoạt động đúng ở runtime đã chọn**. Health tùy chỉnh khi đó là một tín hiệu được kiểm thử, thay vì một điều kiện thuận tiện làm hệ thống báo xanh.