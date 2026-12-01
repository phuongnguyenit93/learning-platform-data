# Nâng phiên bản một khả năng mà vẫn giữ tương thích với dịch vụ đang dùng

## Bối cảnh

Một Internal Developer Platform (IDP) thường cung cấp API self-service để nhóm phát triển tạo dịch vụ từ template, chọn môi trường và yêu cầu tài nguyên. Sau khi nhiều nhóm đã tích hợp API này vào pipeline, CLI hoặc cổng nội bộ, một thay đổi nhỏ ở hợp đồng cũng có thể làm gián đoạn việc tạo dịch vụ.

Trong bài lab này, bạn sẽ nâng cấp khả năng tạo dịch vụ bằng cách cho phép người dùng chọn **runtime profile**. Profile `standard` đáp ứng cấu hình thông thường; profile `high-throughput` dành cho dịch vụ cần thông lượng cao hơn. API hiện tại đã được nhiều consumer sử dụng, vì vậy yêu cầu là bổ sung khả năng mới mà không buộc các consumer cũ phải sửa ngay.

API hiện có nhận yêu cầu tại `POST /api/v1/services`:

```json
{
  "name": "orders-api",
  "template": "java-service",
  "owner": "team-commerce"
}
```

Consumer cũ nhận phản hồi `202 Accepted` với cấu trúc ổn định:

```json
{
  "id": "svc-042",
  "name": "orders-api",
  "status": "provisioning",
  "url": "/services/svc-042"
}
```

Thay đổi cần thực hiện có ba phần: chấp nhận trường `runtimeProfile` tùy chọn trong yêu cầu tạo dịch vụ; dùng `standard` khi consumer không gửi trường này; cung cấp cách tra cứu profile hiệu lực cho consumer mới. Phản hồi tạo dịch vụ hiện tại tiếp tục giữ nguyên các trường và ý nghĩa của chúng.

Trong bài lab, `runtimeProfile` là ví dụ đại diện cho một khả năng nền tảng. Bạn có thể thay tên profile bằng loại worker, lớp tài nguyên, chính sách triển khai hoặc một lựa chọn cấu hình khác của IDP, miễn là vẫn áp dụng các nguyên tắc tương thích trong bài.

## Mục tiêu học tập

Hoàn thành bài lab, bạn có thể:

- Phân biệt thay đổi bổ sung tương thích với thay đổi phá vỡ hợp đồng API.
- Ghi nhận các giả định mà consumer hiện tại đang phụ thuộc vào.
- Mở rộng hợp đồng API theo hướng tùy chọn, có giá trị mặc định ổn định và có khả năng khám phá.
- Thiết kế kiểm thử hợp đồng cho consumer cũ và consumer mới.
- Triển khai theo thứ tự giảm rủi ro, quan sát kết quả và chuẩn bị phương án quay lui.

## Điều kiện tiên quyết

- Có quyền truy cập môi trường phát triển hoặc staging của IDP, cùng tài liệu API hiện hành.
- Có một consumer cũ để kiểm thử, chẳng hạn pipeline, CLI, template hoặc đoạn tích hợp đang gọi `POST /api/v1/services`.
- Có thể gửi HTTP request bằng `curl`, Postman hoặc công cụ tương đương.
- Có quyền tạo và xóa dịch vụ thử nghiệm trong namespace hoặc project riêng.
- Nắm được JSON, HTTP status code và khái niệm kiểm thử hợp đồng API.

Nếu chưa có môi trường IDP chạy được, hãy thực hiện các bước thiết kế và kiểm thử trên hợp đồng giả lập. Ghi rõ phần nào đã kiểm thử bằng fixture và phần nào cần xác nhận lại trên staging; không coi fixture là bằng chứng cho hành vi của hệ thống thật.

## Quy tắc an toàn cho bài lab

Chỉ tạo tài nguyên trong môi trường thử nghiệm được cấp quyền. Đặt tên tài nguyên có tiền tố riêng, ví dụ `lab-compat-orders-api`, và dùng token thử nghiệm có phạm vi quyền tối thiểu. Không đưa token, khóa bí mật hoặc dữ liệu khách hàng vào fixture, log hay tài liệu bằng chứng.

Không chạy thử nghiệm tạo, cập nhật hàng loạt hoặc xóa dịch vụ trên production. Không tự động chuyển profile của các dịch vụ đang tồn tại. Khi cần quay lui, hãy tắt khả năng tạo mới bằng profile mới và xử lý các dịch vụ thử nghiệm đã tạo theo quy trình vòng đời được nền tảng công bố.

## Hoạt động 1 — Ghi nhận hợp đồng và consumer hiện tại

Trước khi thay đổi API, hãy xác định chính xác consumer đang sử dụng điều gì. Đọc tài liệu hoặc mã tích hợp hiện hành và ghi lại ít nhất các thông tin sau:

| Thành phần | Điều cần ghi nhận |
|---|---|
| Endpoint và phương thức | Đường dẫn, HTTP method, phiên bản API |
| Yêu cầu | Trường bắt buộc, trường tùy chọn, kiểu dữ liệu và quy tắc kiểm tra |
| Phản hồi thành công | Status code, tên trường, kiểu dữ liệu và ý nghĩa |
| Phản hồi lỗi | Status code, cấu trúc lỗi và mã lỗi consumer đang xử lý |
| Xác thực | Cách truyền token, quyền cần có và hành vi khi thiếu quyền |
| Tính lặp an toàn | Cách xử lý request lặp, idempotency key nếu có |
| Consumer | Pipeline, CLI, template hoặc dịch vụ nào đang gọi API |

Lưu một fixture cho yêu cầu cũ và một fixture cho phản hồi thành công. Có thể dùng ví dụ dưới đây nếu môi trường lab chưa cung cấp fixture thật:

```json
{
  "name": "lab-compat-orders-api",
  "template": "java-service",
  "owner": "team-commerce"
}
```

Chạy fixture qua consumer cũ hoặc kiểm thử hợp đồng hiện có. Xác nhận consumer đọc được `id`, `name`, `status` và `url`; đồng thời ghi nhận consumer có yêu cầu thứ tự trường, từ chối trường lạ hay giả định một giá trị status cụ thể hay không. JSON object không đảm bảo thứ tự trường, vì vậy consumer nên truy cập theo tên trường.

Tạo một bảng tương thích ban đầu. Với mỗi consumer, ghi phiên bản đang chạy, endpoint được gọi, các trường được đọc và cách xử lý lỗi. Nếu chưa xác định được consumer nào đang dùng API, đánh dấu là **chưa biết** và yêu cầu chủ sở hữu service catalog hoặc nhóm nền tảng xác minh trước khi mở rộng rollout.

**Bằng chứng cần lưu:** fixture request/response, kết quả chạy consumer cũ, danh sách consumer đã xác nhận và các giả định tương thích phát hiện được.

## Hoạt động 2 — Thiết kế thay đổi theo hướng bổ sung

Thiết kế hợp đồng mới theo các quyết định sau:

1. Giữ endpoint `POST /api/v1/services` và các trường bắt buộc hiện tại.
2. Thêm `runtimeProfile` dưới dạng trường tùy chọn. Giá trị được hỗ trợ là `standard` và `high-throughput`.
3. Nếu trường bị bỏ qua, API phải chọn `standard`, tương đương hành vi trước khi nâng cấp.
4. Giữ nguyên status code và cấu trúc phản hồi tạo dịch vụ để consumer cũ tiếp tục xử lý.
5. Cung cấp endpoint tra cứu profile riêng cho consumer mới, ví dụ `GET /api/v1/services/{serviceId}/runtime-profile`.
6. Cung cấp khả năng khám phá để consumer mới biết server có hỗ trợ lựa chọn profile hay không. Ví dụ `GET /api/v1/capabilities` trả về danh sách tính năng đang bật.

Đoạn schema rút gọn sau minh họa hợp đồng yêu cầu sau khi mở rộng:

```yaml
CreateServiceRequest:
  type: object
  required:
    - name
    - template
    - owner
  properties:
    name:
      type: string
      minLength: 1
    template:
      type: string
      minLength: 1
    owner:
      type: string
      minLength: 1
    runtimeProfile:
      type: string
      enum:
        - standard
        - high-throughput
      default: standard
```

Schema này vẫn chấp nhận request cũ vì `runtimeProfile` không nằm trong danh sách `required`. Ví dụ không áp đặt lại chính sách `additionalProperties`; schema thực tế phải giữ đúng quy tắc xử lý trường lạ mà API hiện tại đang công bố. Server mới phải nhận biết trường mới; nếu server cũ từ chối trường lạ, consumer mới cần kiểm tra khả năng trước khi gửi trường đó.

Ví dụ phản hồi của `GET /api/v1/capabilities`:

```json
{
  "capabilities": {
    "runtimeProfileSelection": true,
    "runtimeProfiles": ["standard", "high-throughput"],
    "runtimeProfileLookup": true
  }
}
```

Ví dụ phản hồi của endpoint tra cứu profile:

```json
{
  "serviceId": "svc-042",
  "runtimeProfile": "high-throughput",
  "source": "requested"
}
```

Với bản ghi dịch vụ cũ chưa lưu profile, endpoint tra cứu trả về `standard` và `source` là `legacy-default`. Với dịch vụ mới không truyền profile, `source` có thể là `default`. Hãy thống nhất các giá trị `source` trong schema và tài liệu API trước khi triển khai.

**Phân biệt phiên bản tài liệu và phiên bản API:** có thể tăng phiên bản mô tả hợp đồng theo quy tắc semver, chẳng hạn `1.1.0`, trong khi đường dẫn `/api/v1` vẫn giữ nguyên. Đường dẫn phiên bản lớn chỉ cần thay đổi khi có thay đổi phá vỡ tương thích.

Các thay đổi sau thường có nguy cơ phá vỡ consumer và cần được xem xét cho phiên bản lớn mới hoặc một giai đoạn chuyển đổi có kiểm soát: xóa hoặc đổi tên trường; đổi kiểu dữ liệu; đổi ý nghĩa trường; biến trường tùy chọn thành bắt buộc; thay đổi giá trị mặc định; thay status code hoặc cấu trúc lỗi; thay đổi cách xác thực hay quyền truy cập. Việc thêm trường vào response cũng có thể làm hỏng consumer dùng schema validator nghiêm ngặt. Trong bài lab này, response cũ được giữ nguyên và dữ liệu mới được cung cấp qua endpoint bổ sung.

**Bằng chứng cần lưu:** bản hợp đồng trước/sau, bảng quyết định tương thích và danh sách các thay đổi được xác định là phá vỡ tương thích.

## Hoạt động 3 — Triển khai phần mở rộng và giữ hành vi cũ

Triển khai server trước khi cập nhật consumer. Phần xử lý request cần áp dụng mặc định một cách tường minh:

```typescript
const supportedProfiles = new Set(["standard", "high-throughput"]);
const runtimeProfile = request.runtimeProfile ?? "standard";

if (!supportedProfiles.has(runtimeProfile)) {
  return badRequest({
    code: "INVALID_RUNTIME_PROFILE",
    message: "runtimeProfile must be standard or high-throughput"
  });
}

const service = await createService({
  name: request.name,
  template: request.template,
  owner: request.owner,
  runtimeProfile
});

return accepted({
  id: service.id,
  name: service.name,
  status: service.status,
  url: service.url
});
```

Đây là mã minh họa cho luồng xử lý; hãy chuyển nó sang ngôn ngữ và framework của dịch vụ đang thực hành. Giữ nguyên xử lý xác thực, phân quyền, idempotency và các trường response đã công bố. Không thêm profile vào response cũ nếu chưa đánh giá các consumer có validator nghiêm ngặt.

Với bản ghi cũ chưa có `runtimeProfile`, dùng lớp tương thích khi đọc:

```typescript
function getEffectiveRuntimeProfile(service) {
  return service.runtimeProfile ?? "standard";
}
```

Không cần cập nhật hàng loạt bản ghi cũ chỉ để điền giá trị mặc định. Lớp tương thích giúp hành vi đọc dữ liệu cũ nhất quán mà không tạo một đợt migration có rủi ro ngoài phạm vi bài lab. Nếu nền tảng bắt buộc phải lưu profile vật lý, hãy thiết kế migration riêng, có backup, kiểm thử và kế hoạch quay lui.

Triển khai thêm hai endpoint đã thiết kế ở Hoạt động 2. Endpoint capabilities chỉ quảng bá `runtimeProfileSelection: true` sau khi server có thể xử lý request mới. Endpoint tra cứu phải trả về profile hiệu lực cho cả bản ghi cũ và bản ghi mới. Nếu dùng feature flag, mặc định flag tắt trong lần triển khai đầu; chỉ bật sau khi kiểm thử tương thích cũ đạt yêu cầu.

Consumer mới nên gọi endpoint capabilities trước. Nếu server chưa hỗ trợ tính năng hoặc endpoint capabilities không tồn tại, consumer gửi request cũ mà không có `runtimeProfile`. Khi server xác nhận hỗ trợ, consumer mới mới gửi profile đã chọn. Cách này giúp một consumer mới hoạt động trong giai đoạn các môi trường chưa được nâng cấp đồng thời.

**Bằng chứng cần lưu:** thay đổi schema/API, logic mặc định, logic đọc bản ghi cũ, cấu hình feature flag và kết quả triển khai server trên môi trường thử nghiệm.

## Hoạt động 4 — Kiểm thử hợp đồng và hồi quy

Chạy kiểm thử trên server đã nâng cấp. Dùng tên dịch vụ riêng cho từng ca và idempotency key khác nhau. Nếu môi trường không hỗ trợ idempotency key, ghi nhận cơ chế tương đương mà API đang dùng.

| Ca kiểm thử | Request hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Consumer cũ | Gửi request chỉ có `name`, `template`, `owner` | Vẫn nhận `202`; consumer đọc được các trường response cũ |
| Mặc định | Bỏ qua `runtimeProfile` | Dịch vụ có profile hiệu lực `standard` |
| Profile mới | Gửi `runtimeProfile: high-throughput` sau khi capabilities quảng bá tính năng | Dịch vụ được tạo với profile đã yêu cầu |
| Tra cứu dịch vụ mới | Gọi endpoint runtime-profile với ID vừa tạo | Trả về đúng profile và nguồn giá trị đã thống nhất |
| Tra cứu bản ghi cũ | Dùng fixture hoặc dịch vụ cũ chưa có trường profile | Trả về `standard` với nguồn `legacy-default` |
| Giá trị không hợp lệ | Gửi `runtimeProfile: ultra` | Nhận lỗi `400` với mã `INVALID_RUNTIME_PROFILE`; không tạo dịch vụ |
| Tính lặp an toàn | Gửi lại request với cùng idempotency key | Không tạo thêm dịch vụ ngoài hành vi đã công bố |
| Xác thực | Gửi request thiếu hoặc sai token | Hành vi xác thực cũ vẫn được giữ nguyên |
| Consumer cũ sau nâng cấp | Chạy lại pipeline/CLI/fixture cũ | Không cần sửa consumer và không phát sinh lỗi parse response |

Ví dụ gửi request cũ:

```bash
curl -i -X POST "$IDP_BASE_URL/api/v1/services" \
  -H "Authorization: Bearer $IDP_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-compat-legacy-001" \
  --data '{"name":"lab-compat-legacy","template":"java-service","owner":"team-commerce"}'
```

Ví dụ gửi request có profile mới:

```bash
curl -i -X POST "$IDP_BASE_URL/api/v1/services" \
  -H "Authorization: Bearer $IDP_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: lab-compat-profile-001" \
  --data '{"name":"lab-compat-throughput","template":"java-service","owner":"team-commerce","runtimeProfile":"high-throughput"}'
```

Thay `IDP_BASE_URL` và `IDP_TOKEN` bằng thông tin môi trường thử nghiệm. Không ghi giá trị token vào lịch sử lệnh được chia sẻ hoặc tài liệu bằng chứng. Nếu dùng Postman hoặc công cụ khác, giữ nguyên nội dung request và các điều kiện kiểm thử.

Đối chiếu response của ca consumer cũ với fixture ở Hoạt động 1. So sánh status code, tên trường, kiểu dữ liệu và ý nghĩa; không chỉ kiểm tra rằng request trả về thành công. Với ca lỗi, xác nhận không có tài nguyên dở dang được tạo. Với ca idempotency, kiểm tra cả số lượng tài nguyên và ID được trả về.

Nếu consumer cũ có schema validator nghiêm ngặt, chạy chính validator đó trên response mới. Việc server trả thêm một trường JSON có thể hợp lệ theo một số hợp đồng nhưng vẫn làm hỏng consumer kiểm tra chính xác tập trường; vì vậy response của endpoint cũ trong bài lab không được tự ý mở rộng.

**Bằng chứng cần lưu:** ma trận test có trạng thái PASS/FAIL, request/response đã ẩn thông tin nhạy cảm, log correlation ID và kết quả chạy lại consumer cũ. Mọi ca FAIL phải có nguyên nhân, người xử lý và trạng thái khắc phục.

## Hoạt động 5 — Rollout theo từng bước

Lập kế hoạch phát hành theo thứ tự server trước, consumer sau:

1. **Triển khai server tương thích:** phát hành server có thể nhận request cũ và mới, nhưng giữ feature flag tắt. Chạy toàn bộ kiểm thử consumer cũ.
2. **Kiểm tra khả năng:** xác nhận endpoint capabilities chỉ quảng bá profile khi phần xử lý, lưu trữ và tra cứu đã sẵn sàng.
3. **Bật nhóm thử nghiệm:** bật tính năng cho một team hoặc namespace không quan trọng. Tạo một dịch vụ `standard` và một dịch vụ `high-throughput`.
4. **Cập nhật consumer mới:** chỉ sau khi server đã hỗ trợ, cập nhật template, CLI hoặc pipeline để kiểm tra capabilities và gửi trường mới khi được hỗ trợ.
5. **Theo dõi:** quan sát tỷ lệ lỗi tạo dịch vụ, lỗi `4xx`/`5xx`, thời gian provisioning, số lần request lặp, phân bố profile và lỗi từ consumer cũ. So sánh với baseline trước rollout.
6. **Mở rộng:** tăng dần phạm vi khi các chỉ số ổn định và chủ sở hữu consumer xác nhận không có hồi quy.
7. **Ghi nhận phát hành:** cập nhật tài liệu API, changelog, nhóm consumer đã nâng cấp, thời điểm bật flag và người chịu trách nhiệm xử lý sự cố.

Đặt ngưỡng dừng rollout trước khi bắt đầu, ví dụ tỷ lệ lỗi tạo dịch vụ tăng vượt ngưỡng SLO đã thống nhất hoặc xuất hiện lỗi ở consumer cũ. Không tự chọn một ngưỡng chung cho mọi nền tảng; dùng baseline, SLO và mức độ ảnh hưởng của môi trường đang vận hành.

Nếu tính năng mới gây sự cố, tắt khả năng chọn profile mới cho các request tạo dịch vụ tiếp theo và giữ nguyên endpoint cũ. Các dịch vụ đã tạo với `high-throughput` vẫn cần được xử lý theo quy trình chuyển đổi cấu hình được nền tảng hỗ trợ; tắt feature flag không tự động đổi cấu hình runtime của chúng. Chỉ tắt endpoint tra cứu sau khi xác nhận không còn consumer phụ thuộc vào endpoint đó.

**Bằng chứng cần lưu:** kế hoạch rollout, phạm vi pilot, số liệu trước/sau, quyết định mở rộng hoặc dừng, trạng thái feature flag và phương án xử lý dịch vụ đã tạo.

## Sản phẩm bàn giao

Hoàn thành bài lab bằng một gói bằng chứng có thể được reviewer khác kiểm tra:

| Sản phẩm | Nội dung tối thiểu |
|---|---|
| Baseline hợp đồng | Request/response cũ, status code, xác thực và danh sách consumer |
| Bản thiết kế thay đổi | Schema mới, mặc định, endpoint bổ sung và quy tắc phiên bản |
| Ma trận tương thích | Consumer cũ/mới, hành vi trước/sau và rủi ro còn lại |
| Bộ kiểm thử | Ca legacy, default, profile mới, lỗi, idempotency và xác thực |
| Bằng chứng rollout | Môi trường, phạm vi pilot, số liệu theo dõi và quyết định phát hành |
| Kế hoạch quay lui | Cách tắt tính năng mới và cách xử lý tài nguyên đã tạo |

Mỗi bằng chứng cần có thời điểm, môi trường, phiên bản server/consumer và kết quả. Che token, thông tin cá nhân, URL nội bộ nhạy cảm hoặc dữ liệu không cần thiết trước khi chia sẻ.

## Tiêu chí xác nhận hoàn thành

- [ ] Request cũ vẫn được chấp nhận mà không cần thay đổi consumer.
- [ ] Trường mới là tùy chọn và khi bị bỏ qua có hành vi tương đương trước nâng cấp.
- [ ] Consumer mới có thể khám phá khả năng, chọn profile và tra cứu profile hiệu lực.
- [ ] Dữ liệu dịch vụ cũ không có trường profile vẫn được đọc an toàn.
- [ ] Response và hành vi lỗi của endpoint cũ giữ đúng hợp đồng đã ghi nhận.
- [ ] Kiểm thử giá trị không hợp lệ, idempotency và xác thực đạt yêu cầu.
- [ ] Có kết quả chạy lại consumer cũ trên server mới.
- [ ] Có kế hoạch rollout, ngưỡng dừng và phương án xử lý khi quay lui.
- [ ] Tài nguyên thử nghiệm đã được ghi nhận để cleanup.

## Dọn dẹp sau thực hành

Liệt kê các dịch vụ được tạo bằng tiền tố `lab-compat-`, kiểm tra chủ sở hữu và xác nhận không có consumer nào đang dùng chúng. Xóa hoặc thu hồi tài nguyên bằng workflow vòng đời chính thức của IDP; không tự gọi một endpoint xóa chưa được tài liệu hóa. Nếu cần giữ lại để reviewer kiểm tra, chuyển chủ sở hữu và thời hạn lưu giữ theo quy định của môi trường.

Tắt feature flag thử nghiệm nếu bài lab không dẫn tới rollout thật. Thu hồi token tạm, xóa dữ liệu xác thực khỏi biến môi trường và nơi lưu log theo quy trình của nhóm. Giữ lại fixture đã làm sạch và báo cáo kiểm thử; chúng là bằng chứng của bài lab.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Request cũ bị `400` sau nâng cấp | Trường cũ bị đổi thành bắt buộc, schema mới sai hoặc validator thay đổi | So sánh schema trước/sau; xác nhận chỉ `runtimeProfile` là tùy chọn và các trường bắt buộc cũ không đổi |
| Consumer cũ không parse được response | Response endpoint cũ bị thêm trường, đổi kiểu hoặc đổi tên | So sánh với fixture; khôi phục cấu trúc response đã công bố và chuyển dữ liệu mới sang endpoint bổ sung |
| Consumer mới gửi profile nhưng server báo lỗi | Server chưa hỗ trợ, feature flag chưa bật hoặc consumer bỏ qua capabilities | Kiểm tra capabilities, phiên bản server và trạng thái flag; chỉ gửi trường mới khi server xác nhận hỗ trợ |
| Dịch vụ cũ không có profile | Bản ghi được tạo trước khi có trường mới | Xác nhận lớp tương thích trả `standard` với nguồn `legacy-default`; không chạy migration hàng loạt để che lỗi đọc |
| Profile không hợp lệ vẫn tạo được dịch vụ | Kiểm tra enum ở sai lớp hoặc diễn ra sau khi tạo tài nguyên | Chuyển validation lên trước thao tác tạo; kiểm tra không có tài nguyên dở dang sau lỗi |
| Request lặp tạo nhiều dịch vụ | Idempotency key không được truyền hoặc server thay đổi cách xử lý | Kiểm tra header, phạm vi lưu key và hành vi retry; giữ nguyên hợp đồng idempotency hiện tại |
| Rollback làm dịch vụ đang chạy đổi cấu hình | Quy trình rollback đã gắn việc tắt tính năng với việc thay đổi profile của tài nguyên hiện có | Tách việc ngừng tạo mới khỏi việc chuyển đổi tài nguyên; xử lý từng dịch vụ theo workflow có kiểm soát |

## Câu hỏi suy ngẫm

1. Consumer nào trong hệ thống của bạn có khả năng bị ảnh hưởng cao nhất khi API thay đổi? Bạn đã có bằng chứng nào về cách consumer đó parse request và response?
2. Vì sao thêm trường vào request thường dễ tương thích hơn thêm trường vào response đối với hệ thống có validator nghiêm ngặt?
3. Trong tình huống nào thay đổi giá trị mặc định có thể phá vỡ tương thích dù không đổi tên hay kiểu dữ liệu?
4. Nếu một môi trường chưa được nâng cấp server, consumer mới nên phát hiện và xử lý ra sao?
5. Những thay đổi nào trong bài lab vẫn có thể được phát hành trong `/api/v1`, và thay đổi nào buộc bạn phải thiết kế `/api/v2`?
6. Bạn sẽ dùng chỉ số hoặc tín hiệu nào để quyết định tiếp tục rollout, dừng rollout hay quay lui?

Kết thúc bài lab, hãy viết một đoạn ngắn nêu quyết định phiên bản API, các consumer đã kiểm chứng, rủi ro còn lại và điều kiện để mở rộng rollout. Đoạn này cùng ma trận kiểm thử sẽ giúp nhóm nền tảng đánh giá liệu khả năng mới đã sẵn sàng cho các nhóm phát triển sử dụng hay chưa.
