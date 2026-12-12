# Quản lý consumer cũ còn được triển khai hoặc còn được hỗ trợ

## Mục tiêu bài học

Một lỗi phổ biến trong **consumer-driven contract testing** là kiểm tra provider chỉ với Pact của consumer phiên bản mới nhất. Nhà cung cấp API có thể vượt qua tất cả các Pact trên nhánh `main`, nhưng vẫn phá vỡ một bản consumer cũ **đang chạy ở production** hoặc một ứng dụng đã phát hành **vẫn còn được hỗ trợ**. Đây là rủi ro đặc biệt lớn đối với ứng dụng di động, desktop, kiosk, SDK nhúng, hệ thống đối tác và các đợt triển khai từng phần.

Trong chương **Phiên bản và nhánh** của module kiểm thử hợp đồng Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**, bài học tập trung vào việc bảo vệ đúng những consumer còn có nghĩa vụ tương thích, thay vì giữ mọi phiên bản lịch sử mãi mãi hoặc chỉ kiểm tra một phiên bản mới nhất.

Sau bài này, bạn có thể:

- Phân biệt **consumer version**, **branch**, **deployed version**, **released/supported version** và **Pact content**.
- Giải thích vì sao **consumer cũ còn triển khai** và **consumer cũ còn được hỗ trợ** tạo ra hai loại nghĩa vụ tương thích khác nhau.
- Dùng tư duy về **deployment/release records**, **consumer version selectors** và **verification matrix** của Pact Broker để lựa chọn các Pact cần kiểm tra.
- Thiết kế quy trình **expand → migrate → contract** để đổi response/API mà không phá client cũ.
- Hiểu ý nghĩa của `record-deployment`, `record-release`, `record-support-ended` và `can-i-deploy` trong vòng đời consumer.
- Xử lý trường hợp nhiều version cùng tồn tại, ứng dụng không tự động cập nhật, rolling deployment và chính sách ngừng hỗ trợ.
- Thiết kế quy trình kiểm thử, CI/CD và kiểm toán cho việc gỡ bỏ khả năng tương thích cũ.

## 1. Tình huống: provider mới phá consumer cũ như thế nào?

Giả sử **Pricing** là một Spring Boot provider trả giá sản phẩm. Hai consumer sử dụng Pricing:

- **Checkout Web** được triển khai tập trung, nâng cấp khá nhanh.
- **Checkout Mobile** là ứng dụng cài trên thiết bị; một số người dùng vẫn chạy phiên bản cũ trong nhiều tháng.

Phiên bản ứng dụng cũ cần:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Phiên bản mới dùng tên trường có nghĩa rõ hơn:

~~~json
{
  "sku": "sku-42",
  "unitPriceMinor": 199000,
  "currency": "VND"
}
~~~

Nếu developer Pricing đổi `priceMinor` thành `unitPriceMinor` rồi xóa trường cũ:

- Checkout Web mới có thể tiếp tục hoạt động.
- Checkout Mobile cũ không còn tìm thấy `priceMinor`; nó có thể hiển thị giá bằng 0, báo lỗi parse, hoặc không cho khách thanh toán.
- Pact của Checkout Web mới vẫn PASS vì nó chỉ yêu cầu `unitPriceMinor`.
- Nếu CI không chọn Pact Mobile cũ, một thay đổi **phá vỡ tích hợp đang tồn tại** có thể đi qua deploy gate.

Vấn đề không phải Pact thiếu khả năng phát hiện. Vấn đề là pipeline đã **không kiểm tra đúng tập consumer version vẫn cần phục vụ**.

**Nguyên tắc nền tảng:**

> Provider tương thích với phiên bản consumer mới nhất chưa đủ. Provider phải tương thích với **mọi phiên bản consumer còn thuộc phạm vi triển khai hoặc hỗ trợ mà tổ chức cam kết**, trong đúng môi trường và thời điểm phát hành.

## 2. Năm khái niệm phải giữ riêng

| Khái niệm | Nghĩa trong bài toán | Ví dụ |
| --- | --- | --- |
| **Consumer version** | Một bản build bất biến của ứng dụng consumer | `mobile-checkout build M117` |
| **Branch** | Dòng phát triển/version lineage trong VCS hoặc hệ thống CI | `main`, `release/2.7` |
| **Currently deployed** | Phiên bản thực sự được triển khai trong một môi trường | `checkout-web C220` ở `production` |
| **Released and supported** | Phiên bản đã phát hành tới người dùng/đối tác và vẫn nằm trong chính sách hỗ trợ | `mobile-checkout M117` còn được hỗ trợ |
| **Pact content** | Nội dung các interaction, matcher và state mà consumer yêu cầu | Pact yêu cầu trường `priceMinor` |

Một **branch** không phải một **deployment**. Tên `main` chỉ nói về dòng code; nó không xác nhận build mới nhất của nhánh đó đã lên production.

Một **consumer version** không đồng nghĩa **Pact content duy nhất**. Hai build của cùng consumer có thể xuất ra cùng nội dung Pact nếu chỉ sửa UI không ảnh hưởng API. Ngược lại, một build mới có thể thêm interaction và thay đổi nội dung Pact.

Một **release** cũng không phải một **deployment**:

- Web hoặc service chạy trên hạ tầng do đội ngũ kiểm soát: thường có thể xác định bản build nào đang chạy ở môi trường nào bằng **deployment record**.
- Mobile hoặc desktop được phân phối cho người dùng tự cài đặt: có thể có **nhiều bản đã phát hành cùng lúc**, và nhóm không thể tự đổi tất cả client sang bản mới. Cần theo dõi **release và thời điểm kết thúc hỗ trợ**.

### 2.1. “Cũ” là cũ so với cái gì?

Có ít nhất ba cách gọi cũ:

1. Cũ so với branch `main` hiện tại.
2. Cũ so với build mới nhất đã phát hành.
3. Cũ so với build đang chạy trong production.

Không cách nào trong ba cách trên tự trả lời câu hỏi **có còn phải tương thích không**. Một build đã phát hành từ lâu vẫn có thể phục vụ khách hàng hợp lệ. Ngược lại, một build mới hơn từng triển khai trên staging nhưng không được đưa ra production có thể không phải đối tượng phải tương thích ở production.

## 3. Hai lớp nghĩa vụ: đang triển khai và còn được hỗ trợ

### 3.1. Consumer cũ vẫn đang triển khai

Ví dụ:

~~~text
Environment production:

checkout-web C218: vẫn chạy trên một số instance
checkout-web C220: đang triển khai dần, chiếm phần còn lại
pricing P310: provider candidate sắp lên production
~~~

Trong quá trình **rolling deployment** hoặc canary, có thể tạm thời nhiều bản consumer cùng gửi request. Nếu Pricing P310 chỉ hỗ trợ C220 mà không còn hỗ trợ C218, các instance cũ sẽ lỗi ngay trong thời gian chuyển đổi.

Điều cần bảo vệ:

- Những consumer version **thực sự còn chạy**, không chỉ bản cuối cùng khi rollout hoàn tất.
- Các interaction mà mỗi phiên bản sử dụng.
- Môi trường tương ứng: production, staging hoặc môi trường khách hàng riêng.

Nếu cơ chế ghi nhận deployment của dự án/Broker không phản ánh tốt nhiều instance cùng lúc, đừng vội coi phiên bản C218 đã biến mất chỉ vì một lần cập nhật deployment record. Cần có mô hình environment/instance phù hợp và một **nguồn inventory triển khai** đáng tin.

### 3.2. Consumer cũ đã phát hành nhưng còn được hỗ trợ

Ví dụ:

~~~text
Mobile app release history:

M116: đã hết hỗ trợ theo chính sách
M117: còn được hỗ trợ
M118: còn được hỗ trợ
M119: bản mới nhất, còn được hỗ trợ
~~~

Không có cách nào đảm bảo tất cả người dùng Mobile cập nhật ngay. Dù M119 đã được phát hành, M117 vẫn có thể dùng Pricing API trong vài tháng tiếp theo.

Điều cần bảo vệ:

- **Mỗi release vẫn được hỗ trợ** theo chính sách sản phẩm, SLA hoặc hợp đồng với đối tác.
- Pact của các release đó, dù branch tạo ra chúng không còn hoạt động.
- Những môi trường mà release có thể gọi tới, chẳng hạn production hoặc regional backend.

**Đã phát hành** không tự động có nghĩa **còn được hỗ trợ vô thời hạn**. Phải có quy trình xác định chính thức thời điểm một release kết thúc hỗ trợ và ghi lại thay đổi đó.

### 3.3. “Còn người dùng” và “còn hỗ trợ” không hoàn toàn giống nhau

Telemetry có thể ghi nhận một số thiết bị vẫn sử dụng M116 sau ngày kết thúc hỗ trợ. Về chính sách tương thích, đội ngũ cần phân biệt:

- **Đang được hỗ trợ:** nghĩa vụ do tổ chức chủ động cam kết.
- **Còn sử dụng thực tế:** quan sát qua phiên bản client, lưu lượng, doanh thu hoặc đối tác.
- **Đã hết hỗ trợ nhưng còn hoạt động:** vấn đề cần quyết định về giao tiếp, mức chấp nhận rủi ro và kế hoạch ngừng hỗ trợ.

Pact Broker giúp **ghi nhận và kiểm tra tương thích theo dữ liệu version/release**, nhưng nó không tự phát hiện tất cả ứng dụng đã cài trên thiết bị và không tự quyết định chính sách hỗ trợ thay nhóm sản phẩm.

## 4. Phác họa ma trận version phải bảo vệ

Giả sử trong giai đoạn đổi tên trường giá:

| Consumer | Version | Trạng thái | Contract cần bảo vệ | Hành động |
| --- | --- | --- | --- | --- |
| Checkout Web | C220 | Production | `unitPriceMinor` | Bắt buộc verify |
| Checkout Web | C218 | Còn trong rolling rollout | `priceMinor` | Bắt buộc verify cho tới khi hết instance |
| Checkout Mobile | M117 | Released, supported | `priceMinor` | Bắt buộc verify |
| Checkout Mobile | M118 | Released, supported | `priceMinor` | Bắt buộc verify |
| Checkout Mobile | M119 | Released, supported | `unitPriceMinor` | Bắt buộc verify |
| Checkout Mobile | M116 | Support ended | `priceMinor` | Không còn bắt buộc theo chính sách hiện hành |
| Checkout Web | C221 | Feature branch chưa triển khai | Thêm `discountMinor` | Kiểm tra sớm theo chính sách branch/WIP, chưa đồng nghĩa cần phục vụ production |

Nếu candidate **Pricing P310** chỉ trả `unitPriceMinor`, nó sẽ có nguy cơ phá C218, M117 và M118. Nếu Pricing P310 trả **cả hai trường**, nó có thể duy trì tương thích với các version còn nghĩa vụ, trong khi consumer mới di chuyển dần.

### 4.1. Đếm theo contract hay theo build?

Hai consumer version M117 và M118 có thể sinh cùng Pact content. Về mặt khả năng khớp dữ liệu, chạy verification một lần trên **cùng nội dung hợp đồng và cùng provider build** có thể đủ để cho ra bằng chứng kỹ thuật giống nhau. Tuy nhiên, **quan hệ version và release** vẫn cần chính xác để Pact Broker đánh giá đúng phiên bản đang triển khai/hỗ trợ.

Không xóa M118 khỏi inventory chỉ vì Pact giống M117. Broker có thể tái sử dụng thông tin tương đương theo cơ chế nội dung/verification của phiên bản được hỗ trợ, nhưng CI phải tôn trọng kết quả và ma trận chính thức; không tự tạo liên kết phiên bản bằng suy đoán.

## 5. Pact Broker lưu thông tin gì để ra quyết định?

Pact Broker quản lý **Pact publication**, các **pacticipant version**, branch, kết quả verification và thông tin triển khai/phát hành. Các quan hệ đó cho phép trả lời câu hỏi tương thích theo cặp phiên bản.

Một ma trận khái niệm:

~~~text
Provider candidate: pricing P310

Consumer versions cần phục vụ:
  checkout-web C218 (deployed)
  checkout-web C220 (deployed)
  checkout-mobile M117 (released, supported)
  checkout-mobile M118 (released, supported)
  checkout-mobile M119 (released, supported)

Verification:
  P310 vs Pact(C218): PASS/FAIL/missing
  P310 vs Pact(C220): PASS/FAIL/missing
  P310 vs Pact(M117): PASS/FAIL/missing
  P310 vs Pact(M118): PASS/FAIL/missing
  P310 vs Pact(M119): PASS/FAIL/missing

Decision:
  Chỉ cho phép triển khai khi bằng chứng tương thích theo policy là đủ.
~~~

Phân biệt:

- **FAIL:** đã chạy verification và phát hiện không tương thích.
- **Missing/unknown:** chưa có kết quả tương ứng. Không được suy luận rằng “không có lỗi” đồng nghĩa PASS.
- **PASS:** đã có bằng chứng verification cho cặp nội dung/phiên bản được chọn theo cơ chế của Broker.

### 5.1. Cần ghi nhận deployment thực tế

Ví dụ cú pháp CLI **minh họa** của Pact Broker CLI:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C220 \
  --environment production
~~~

Ý nghĩa: ghi nhận Checkout Web C220 được triển khai vào môi trường production. Trong pipeline thật, chỉ gọi lệnh sau khi **deployment thực sự thành công**, dùng version bất biến khớp với build artifact được chạy.

Không gọi `record-deployment` trong bước build rồi tự cho rằng code đã lên production.

### 5.2. Cần ghi nhận release vẫn được hỗ trợ

Với ứng dụng Mobile đã xuất bản bản M117:

~~~bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M117 \
  --environment production
~~~

Ý nghĩa: ghi nhận M117 đã được **phát hành** vào phạm vi môi trường được quản lý, không có nghĩa tất cả thiết bị hiện đang chạy M117. M117 có thể tiếp tục xuất hiện trong tập released versions còn được hỗ trợ cho tới khi tổ chức ghi nhận kết thúc hỗ trợ.

### 5.3. Ghi nhận kết thúc hỗ trợ đúng thời điểm

Khi đã quyết định M116 hết nghĩa vụ hỗ trợ và các điều kiện ngừng hỗ trợ được đáp ứng, workflow có thể ghi:

~~~bash
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M116 \
  --environment production
~~~

Ý nghĩa: cập nhật trạng thái hỗ trợ theo cơ chế Pact Broker dùng cho released versions. Đây **không phải** lệnh xóa một Pact cũ, cũng không phải hành động tự gỡ ứng dụng khỏi máy của người dùng.

Các lệnh được minh họa theo kiểu Pact Broker CLI; tên option/hành vi cụ thể cần đối chiếu phiên bản CLI và Broker mà dự án dùng trước khi áp dụng. Một số tổ chức quản lý support policy bên ngoài Broker rồi đồng bộ sự kiện qua API/CI.

**Cảnh báo:** ngừng hỗ trợ chỉ vì muốn `can-i-deploy` chuyển sang PASS là một hành động sai quy trình. Trước tiên phải có quyết định chính sách hỗ trợ, thông báo cho bên liên quan và kế hoạch tác động đối với khách hàng.

## 6. Selectors: tìm những Pact đúng, không chỉ chọn main

Provider verification lấy Pact bằng **consumer version selectors**. Nếu chỉ chọn latest main branch của Checkout, bạn có thể bỏ sót Pact của release Mobile M117 còn được hỗ trợ hoặc build Web C218 đang chạy production.

Một policy phổ biến là kết hợp:

1. Consumer versions **currently deployed or released-and-supported** trong môi trường liên quan.
2. Consumer **main branch** để sớm phát hiện thay đổi đang phát triển.
3. Những consumer Pact mới cần xem xét qua **WIP/pending policy** nếu được tổ chức sử dụng.

### 6.1. Mô hình cấu hình selectors

Ví dụ JSON **mô tả ý tưởng**, không phải file cấu hình xác nhận tương thích với mọi Pact JVM version:

~~~json
{
  "consumerVersionSelectors": [
    {
      "deployedOrReleased": true,
      "environment": "production"
    },
    {
      "mainBranch": true
    }
  ],
  "includeWipPactsSince": "2026-01-01",
  "enablePending": true
}
~~~

Ý nghĩa từng thành phần:

- `deployedOrReleased` cho phép chọn các Pact liên quan đến những consumer version đang triển khai hoặc đang thuộc tập release được hỗ trợ của môi trường đã chỉ định, theo khả năng của Broker.
- `mainBranch` bổ sung Pact từ luồng phát triển chính cho phản hồi sớm.
- WIP giúp đưa hợp đồng mới vào quá trình khám phá và verification theo chính sách dự án.
- Pending ảnh hưởng đến cách hiểu **build failure policy** khi một consumer Pact mới chưa được provider chấp nhận; **không biến kết quả verification FAIL thành PASS**.

**Lưu ý:** nếu lựa chọn chỉ có main branch, nguy cơ bỏ sót consumer cũ là rất rõ. Nếu chỉ lấy deployedOrReleased, developer có thể phát hiện muộn thay đổi từ branch tương lai. Hai nhóm thường bổ sung cho nhau.

### 6.2. Chọn production hay staging?

Câu hỏi phải bắt đầu từ **mục đích test**:

- Provider candidate chuẩn bị lên **production**: cần đủ bằng chứng tương thích với các consumer version có liên quan đến **production**.
- Provider đang chạy ở **staging**: có thể cần Pact của consumer staging và các version phục vụ kiểm thử tích hợp.
- Một provider phục vụ **nhiều region/tenant với lịch triển khai khác nhau**: cần mô hình environment và inventory phù hợp từng vùng, không tùy tiện coi tất cả region là cùng một trạng thái version.

Nếu hệ thống triển khai song song nhiều phiên bản trong cùng môi trường, phải kiểm tra xem deployment model và cách ghi nhận thực tế có bảo toàn các version đang hoạt động không. Cần duy trì inventory độc lập khi Broker không nhận đủ chi tiết của rolling/canary deployment.

## 7. Vai trò của can-i-deploy

`can-i-deploy` đặt câu hỏi: **“Bản build này có thể an toàn đi vào môi trường đích với những phiên bản bên kia đang có liên quan hay không?”**

Ví dụ một provider candidate Pricing:

~~~bash
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version P310 \
  --to-environment production
~~~

Khi được cung cấp dữ liệu triển khai, phát hành và verification phù hợp, Pact Broker có thể đánh giá ma trận tương thích đối với môi trường đích.

### 7.1. Điều kiện PASS không chỉ là “Pact provider tests xanh”

Cần đồng thời:

- Đúng provider version P310 đang chuẩn bị deploy.
- Đúng Pact của các consumer versions có liên quan.
- Có verification result thích hợp cho các cặp version/contract.
- Có thông tin deployment/release/support status phản ánh hiện trạng môi trường.
- Không có cặp bắt buộc nào đang FAIL hoặc thiếu bằng chứng theo policy.

**Nếu thiếu dữ liệu triển khai/hỗ trợ**, không nên giải thích một kết quả thuận lợi là đã bao phủ mọi consumer cũ. Broker không thể suy luận được bản Mobile nào còn được hỗ trợ nếu không có thông tin để xác định.

### 7.2. Đánh giá hai chiều khi phối hợp rollout

Có thể xuất hiện hai câu hỏi khác nhau:

- **Pricing P310 có được lên production không?** Phải phù hợp với các Checkout version đang sử dụng Pricing.
- **Checkout Mobile M119 có thể phát hành không?** Phải phù hợp với Pricing version đang được dùng trong môi trường mà Mobile sẽ gọi tới.

Lý tưởng là CI của **cả provider và consumer** đều kiểm tra khả năng triển khai/phát hành theo đúng môi trường. Không sử dụng kết quả “Pricing an toàn” để kết luận bất kỳ bản Checkout mới nào cũng an toàn.

### 7.3. Không biến “no verification result” thành PASS

Trong thực tế có ba nhánh:

~~~mermaid
flowchart TD
    A["Provider candidate P310 chuẩn bị deploy"] --> B["Chọn consumer versions deployed/released"]
    B --> C{"Mỗi cặp cần có verification result?"}
    C -- "Thiếu" --> M["Chặn hoặc bổ sung verification theo policy"]
    C -- "Có" --> D{"Tất cả cặp bắt buộc tương thích?"}
    D -- "Không" --> F["Dừng rollout / sửa tương thích"]
    D -- "Có" --> E["Tiếp tục release gate và triển khai"]
~~~

Không coi “chưa tìm thấy Pact” là tương đương “không có consumer”. Cần phân biệt thật sự không còn consumer nào liên quan với việc selectors, Broker credentials hoặc deployment records bị sai.

## 8. Thay đổi API an toàn: expand → migrate → contract

Ví dụ chuyển trường `priceMinor` sang `unitPriceMinor`. Chiến lược an toàn thường gồm ba giai đoạn.

### 8.1. Expand: provider hỗ trợ cả cũ và mới

Pricing cập nhật response để **thêm trường mới nhưng giữ trường cũ**:

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "unitPriceMinor": 199000,
  "currency": "VND"
}
~~~

Trong đa số consumer Pact JSON thông thường, response có thể chứa **trường bổ sung** mà consumer không yêu cầu; việc thêm field là cách mở rộng tương thích nếu consumer không cấm trường bổ sung bằng quy tắc khác.

Spring Boot provider có thể dùng DTO minh họa:

~~~java
public record PriceResponse(
    String sku,
    long priceMinor,
    long unitPriceMinor,
    String currency
) {}

@RestController
@RequestMapping("/api/v1/prices")
class PriceController {

    private final PriceService service;

    PriceController(PriceService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    PriceResponse getPrice(@PathVariable String sku) {
        Price price = service.getPrice(sku);
        long minor = price.unitPriceMinor();

        return new PriceResponse(
            sku,
            minor,  // trường cũ vẫn có giá trị đúng
            minor,  // trường mới
            price.currency()
        );
    }
}
~~~

Đây là **đoạn code minh họa**, cần kiểm tra controller/service thực tế và kiểu tiền tệ của dự án. Với hệ thống có các quy tắc giảm giá phức tạp, bảo đảm hai trường có **ngữ nghĩa đã thống nhất**, không chỉ trùng giá trị trong một fixture.

### 8.2. Migrate: chuyển consumer dần

Lộ trình:

1. Publish/bật Pricing mới có cả hai trường.
2. Checkout Web cập nhật client đọc `unitPriceMinor` và publish Pact mới.
3. Checkout Mobile phiên bản M119 cập nhật tương tự, publish Pact với version thực của binary.
4. Rollout client theo khả năng cập nhật của từng kênh.
5. Tiếp tục verify Pricing với **Pact của consumer cũ còn deployed/supported**.

Ví dụ Pact cũ ở phía consumer có thể mô tả:

~~~java
new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("priceMinor", 199000)
    .stringValue("currency", "VND");
~~~

Pact mới mô tả:

~~~java
new PactDslJsonBody()
    .stringValue("sku", "sku-42")
    .numberType("unitPriceMinor", 199000)
    .stringValue("currency", "VND");
~~~

Những matcher kiểu số bảo vệ **sự tồn tại và kiểu dữ liệu** của trường tương ứng, không tự chứng minh phép tính giá đúng. Để phát hiện lỗi nghiệp vụ như đơn giá giảm sai hoặc làm tròn sai, dùng matcher/expectation theo nhu cầu consumer và test logic giá bổ sung.

### 8.3. Contract: chỉ xóa trường cũ khi đủ điều kiện

Việc xóa `priceMinor` chỉ hợp lý khi:

- Checkout Web C218 thực sự đã hết chạy trong các môi trường liên quan.
- Mobile M117/M118 đã hết nghĩa vụ hỗ trợ **và** chính sách ngừng hỗ trợ được hoàn thành.
- Các consumer khác như partner API, kiosk hoặc service nội bộ không còn phụ thuộc trường cũ.
- Pact Broker deployment/release/support records phản ánh sự chuyển đổi đó.
- Candidate Pricing bỏ field đã được verify với những Pact vẫn phải hỗ trợ.
- `can-i-deploy` cho môi trường đích được đánh giá trên dữ liệu version đầy đủ.

**Không dựa vào số ngày tính từ lần đổi code** để tự quyết định xóa trường, ví dụ “sau 30 ngày thì chắc không còn consumer cũ”. Cần sự kiện hoặc dữ liệu có cơ sở để kết luận đã hết nghĩa vụ hỗ trợ.

## 9. Ví dụ phát hành ứng dụng Mobile và lifecycle hỗ trợ

Một mobile app có thể được phát hành trên app store và tồn tại lâu sau ngày release. Bài toán được mô tả như sau:

~~~mermaid
sequenceDiagram
    participant M as Mobile CI
    participant B as Pact Broker
    participant S as App Store / Release
    participant P as Pricing CI
    participant G as Deployment Gate
    M->>M: Build M119 + chạy Pact consumer tests
    M->>B: Publish Pact với version M119, branch chính xác
    M->>G: Kiểm tra tương thích M119 trước phát hành
    G->>B: can-i-deploy cho môi trường liên quan
    S->>S: Phát hành binary M119 cho người dùng
    M->>B: Ghi record-release M119 sau release thực
    P->>B: Chọn Pact từ deployed/released consumers
    P->>P: Verify Pricing candidate với M117, M118, M119
    P->>B: Publish provider verification results
    P->>G: can-i-deploy Pricing candidate
    G->>B: Đánh giá consumer version còn nghĩa vụ
~~~

Trong thực tế, bước “record-release sau release thực” có thể được kích hoạt bởi hệ thống phát hành, sự kiện phê duyệt hoặc xác nhận từ store. Không đánh dấu released ngay từ lúc upload binary chưa được phân phối nếu nghiệp vụ xem đó chưa phải release.

### 9.1. Kết thúc hỗ trợ là một quyết định sản phẩm

Một workflow kết thúc hỗ trợ M117 có thể gồm:

1. Đối chiếu chính sách hỗ trợ: thời gian hỗ trợ tối thiểu, cam kết với khách hàng và quy định pháp lý liên quan.
2. Kiểm tra người dùng thực tế, lưu lượng và phân bố version (để đánh giá tác động; telemetry không tự thay cho chính sách).
3. Thông báo kế hoạch ngừng hỗ trợ và khả năng nâng cấp.
4. Đảm bảo có đường nâng cấp khả thi, không buộc người dùng vào một phiên bản không còn chạy trên thiết bị của họ mà chưa có kế hoạch xử lý.
5. Nhận phê duyệt từ owner của sản phẩm/consumer và owner của API provider khi cần.
6. Ghi nhận **support ended** trong hệ thống chính sách và Pact Broker tương ứng.
7. Cho phép các release gate sau đó bỏ nghĩa vụ tương thích với M117 theo chính sách, nhưng vẫn theo dõi lưu lượng nếu có rủi ro vận hành.

**Không tự xóa Pact** để làm ma trận “sạch”. Pact là một phần chứng cứ lịch sử của những nghĩa vụ từng tồn tại.

## 10. Đối tác bên ngoài, SDK và các consumer không do ta quản lý

Vấn đề còn phức tạp hơn khi API được gọi bởi:

- Đối tác thanh toán với nhịp triển khai riêng.
- SDK Java được nhúng vào sản phẩm khách hàng.
- Thiết bị kiosk hoặc máy POS ít được cập nhật.
- Desktop client có nhiều nhánh phát hành dài hạn (LTS).
- Khách hàng enterprise có môi trường chuyên biệt.

Đối với những consumer này:

**Một version mới có thể đã tồn tại nhưng không đồng nghĩa tất cả deployment cũ đã được thay thế.** Nếu bên provider không có quyền xem runtime của đối tác, cần một hợp đồng vận hành rõ:

- Đối tác cung cấp các Pact consumer tương ứng với bản họ đang hỗ trợ.
- Quy ước cách gắn Pact với version/branch/release.
- Nghĩa vụ thông báo trước khi bỏ tương thích.
- Cách xác nhận một version không còn được triển khai hoặc hỗ trợ.
- API deprecation window và chính sách migration.

Nếu consumer không xuất bản Pact vì nằm ngoài quyền kiểm soát của đội ngũ, có thể bổ sung **compatibility fixtures** hoặc một chương trình test API/SDK tương đương; tuy nhiên cần ghi rõ đó **không phải Pact do chính consumer xác nhận**. Không giả mạo một Pact rồi tuyên bố đã có bằng chứng consumer-driven nếu bên consumer chưa kiểm tra client thực của họ.

## 11. Version và Pact publication phải có nguồn gốc bất biến

Lỗi phổ biến:

~~~text
CI publishes Pact with consumerVersion = "latest"
Provider publishes verification with providerVersion = "main"
~~~

Các nhãn này không chỉ tới **một artifact bất biến**. Một tuần sau, `latest` đã thay đổi nhưng kết quả verification cũ vẫn có thể bị diễn giải nhầm.

Thực hành tốt:

- **Consumer version** gắn với commit SHA, build ID hoặc mã binary release có thể truy xuất tới nội dung build.
- **Provider version** gắn đúng commit/build artifact đã được chạy verification.
- **Branch name** là metadata bổ sung, không dùng thay thế version bất biến.
- **Deployment record** được ghi sau khi triển khai thực sự thành công, dùng chính version chạy ở môi trường đó.
- **Release record** được ghi cho đúng bản binary/package đã phân phối.
- **Support-ended** không làm đổi nội dung Pact hoặc tái gán version.
- **Verification result** gắn đúng Pact content và provider version, không chỉ báo cáo “pipeline green”.

Ví dụ version scheme:

~~~text
checkout-web:  git SHA C220 (build 2026.12.12.3)
checkout-mobile: app 2.7.4+build119 (commit M119)
pricing:       git SHA P310 (image digest sha256:...)
~~~

Các chuỗi C220/M119/P310 chỉ là mã minh họa. Trong dự án thật, cần version có thể đối chiếu với artifact và source code được lưu/triển khai.

## 12. Pending và WIP: bảo vệ main mà không quên consumer cũ

Khi Checkout Mobile feature branch đưa ra field mới, Pricing main có thể chưa thực hiện field đó. Nếu mọi Pact mới làm fail ngay provider main build, team có thể gặp khó khăn trong phối hợp phát triển.

Pact Broker hỗ trợ các khái niệm như **pending pacts** và **WIP pacts**, được dùng tùy phiên bản và cấu hình:

- **Pending** cho phép điều chỉnh cách **một Pact mới chưa được provider chấp nhận** ảnh hưởng exit code của provider verification; kết quả verification thực tế vẫn phải được ghi chính xác.
- **WIP** giúp đưa các Pact mới phù hợp vào tập verification để phát hiện sớm nhu cầu mà provider chưa đáp ứng.
- **Deployed/released consumer Pact** phản ánh những version đang có nghĩa vụ thực tế trong môi trường/đối tượng hỗ trợ.

Đừng dùng pending để che lỗi của **consumer cũ đã triển khai hoặc đang được hỗ trợ**. Một FAIL với consumer production không phải việc có thể bỏ qua chỉ vì nhánh provider cần giữ CI xanh.

Điểm phân biệt:

| Trường hợp | Ý nghĩa |
| --- | --- |
| Pact của consumer feature mới FAIL ở Pricing main | Tín hiệu phối hợp; có thể áp dụng pending/WIP policy |
| Pact của Mobile M117 còn hỗ trợ FAIL ở Pricing candidate | Rủi ro phá compatibility hiện tại; phải xử lý trước deploy |
| Pact của consumer đã hết hỗ trợ vẫn FAIL | Không nhất thiết chặn theo chính sách hiện hành; giữ lịch sử rõ |
| Không có verification result cho M118 còn hỗ trợ | Thiếu bằng chứng; chưa thể kết luận an toàn |
| Build exit code bằng 0 nhưng pending verification có FAIL | Không được giải thích thành mọi consumer đều tương thích |

## 13. CI/CD: chạy các kiểm tra ở đúng thời điểm

Một chiến lược đa nguồn trigger:

| Sự kiện | Hành động CI/CD | Mục tiêu |
| --- | --- | --- |
| Consumer push/PR | Consumer Pact test, publish Pact cho version/branch | Nắm kỳ vọng mới |
| Consumer publish Pact cần verify | Broker webhook kích hoạt provider verification nếu có cấu hình | Phát hiện provider chưa đáp ứng yêu cầu mới |
| Provider push/PR | Verify Pact selectors phù hợp với provider candidate | Phát hiện thay đổi provider làm vỡ consumer |
| Consumer deploy/release | Ghi record-deployment hoặc record-release sau sự kiện thực | Cập nhật tập version có nghĩa vụ |
| Consumer hết hỗ trợ | Phê duyệt chính sách rồi ghi support ended | Kết thúc nghĩa vụ tương thích có kiểm soát |
| Trước deploy provider | `can-i-deploy` đến môi trường đích | Chặn khi có FAIL hoặc thiếu bằng chứng liên quan |
| Sau deploy provider | Ghi record-deployment chính xác; chạy smoke test | Cập nhật thực tế môi trường |

### 13.1. Một pipeline provider Spring Boot minh họa

Giả sử Pricing build P310 chạy Pact JVM provider verification:

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository prices;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has price 199000 VND")
    void availablePrice() {
        prices.deleteBySku("sku-42");
        prices.save(new PriceEntity(
            "sku-42", 199000L, "VND"
        ));
    }

    @AfterEach
    void cleanup() {
        prices.deleteBySku("sku-42");
    }
}
~~~

Đây là **khung minh họa**, không phải file Java tự biên dịch độc lập. Dự án phải bổ sung imports, dependency Pact JVM/JUnit 5, cấu hình Broker/selectors, datasource test và Spring Boot classes.

Điểm quan trọng trong bài **không phải syntax của `@State`** mà là **tập Pact được lấy về**:

- Nếu cấu hình chỉ chọn Checkout Web main, test có thể hoàn toàn bỏ qua Mobile M117.
- Nếu chọn deployed/released versions phù hợp, cùng Pricing build phải đối diện các kỳ vọng cũ như `priceMinor`.
- Nếu provider chỉ mock controller trả JSON đúng sẵn, verification xanh không đủ chứng minh service thật đáp ứng các Pact; phải giữ đường tạo response thực cần kiểm tra.
- Nếu database dùng chung cho CI workers, fixture có thể đè nhau và gây false failure; dùng test database/schema cô lập.

### 13.2. Checklist job release

Một release job có thể đi theo thứ tự:

~~~text
1. Build Pricing từ commit P310.
2. Chạy unit/integration tests, database migration tests.
3. Chạy Pact provider verification:
   - consumer versions deployed/released trong production,
   - main branch hoặc WIP theo policy.
4. Publish provider verification results gắn với P310.
5. Gọi can-i-deploy cho Pricing P310 vào production.
6. Nếu đủ bằng chứng mới deploy P310.
7. Khi deployment thực sự xong, ghi record-deployment P310.
8. Tiếp tục smoke test/monitoring, giữ khả năng rollback.
~~~

**Lưu ý:** rollback provider về phiên bản cũ cũng phải xem xét tập consumer hiện tại. Một Pricing P307 từng an toàn với Checkout cũ **chưa chắc** còn tương thích với Checkout mới đã được phát hành sau đó.

## 14. Các failure mode khó phát hiện

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Provider CI xanh nhưng Mobile cũ crash | Chỉ chọn Pact `mainBranch` mới nhất | Bổ sung deployed/released selectors |
| Checkout Web cũ lỗi trong 10 phút rollout | Deployment inventory đánh dấu phiên bản cũ đã hết quá sớm | Ghi đúng trạng thái coexistence hoặc chặn tới khi rollout hoàn tất |
| Mobile M117 chưa có trong matrix | Không ghi record-release hoặc sai environment | Đồng bộ release record và environment policy |
| Broker vẫn yêu cầu M116 đã hết hỗ trợ | Chưa ghi support-ended hoặc nhầm release record | Kiểm tra quy trình phê duyệt và đồng bộ metadata |
| Provider P310 có PASS với Pact mới, FAIL với Pact cũ | API bỏ trường cũ khi consumer chưa migrate | Triển khai expand/migrate/contract |
| can-i-deploy trả không đủ bằng chứng | Thiếu verification hoặc dữ liệu deployment/release | Bổ sung job/records, không lách gate |
| Job CI xanh nhờ pending nhưng consumer production bị ảnh hưởng | Nhầm build pass với contract pass hoặc pending áp dụng sai | Xem verification result thực và chính sách gate |
| Hai bản Mobile cùng Pact nhưng mất một version trong audit | Gộp lịch sử version thủ công vì nội dung giống | Giữ version/release records bất biến |
| Không thể xác định bản SDK đối tác đang chạy | Thiếu inventory và cam kết báo cáo | Lập support policy và dữ liệu xác nhận từ đối tác |
| Xóa code legacy nhưng service rollback không được | Code mới và rollback path không được đánh giá theo version matrix | Kiểm tra rollback compatibility hai chiều |
| Thêm field mới vẫn khiến client cũ lỗi | Consumer sử dụng strict deserializer hoặc schema nghiêm ngặt | Dựa vào Pact client thực và test dữ liệu bổ sung; không giả định extra field luôn an toàn |
| Branch cũ biến mất nhưng app vẫn hoạt động | Dùng branch lifecycle thay release lifecycle | Đánh giá support theo binary/release, không theo branch tồn tại |

## 15. Một tình huống hoàn chỉnh từ lỗi tới gỡ bỏ tương thích

### Giai đoạn 1 — Phát hiện rủi ro

Pricing P310 bỏ `priceMinor` để chỉ trả `unitPriceMinor`. Pipeline provider chọn Pact của Checkout Web C220 (PASS), nhưng thiếu Mobile M117/M118.

Kiểm tra release inventory cho thấy M117 và M118 còn được hỗ trợ. Đây là dấu hiệu **chưa đủ bằng chứng**. Chưa thể cho phép Pricing P310 lên production chỉ vì Pact mới đã PASS.

### Giai đoạn 2 — Bổ sung sự thật vào Broker

Đảm bảo Checkout Mobile đã publish Pact đúng version M117/M118 và có release records cho đúng môi trường. Bổ sung selectors deployed/released vào Pricing CI.

Khi chạy lại, Pact M117 và M118 yêu cầu `priceMinor`, còn Pricing P310 không có trường đó. Provider verification FAIL — **một lỗi thật đã được tìm thấy trước production**.

### Giai đoạn 3 — Sửa provider theo hướng tương thích

Pricing P311 trả cả `priceMinor` và `unitPriceMinor`. CI chạy cùng bộ Pact:

~~~text
P311 / Web C220 : PASS
P311 / Web C218 : PASS
P311 / Mobile M117 : PASS
P311 / Mobile M118 : PASS
P311 / Mobile M119 : PASS
~~~

Sau đó `can-i-deploy` cho production có cơ sở đánh giá đầy đủ, với điều kiện deployment/release metadata chính xác và không còn cặp bắt buộc thiếu bằng chứng.

### Giai đoạn 4 — Migration

Checkout Web hoàn tất rollout, C218 không còn chạy; Mobile phát hành M120 sử dụng trường mới và khuyến khích nâng cấp. Dù vậy M117/M118 vẫn còn trong hỗ trợ nên Pricing **chưa được xóa** `priceMinor`.

### Giai đoạn 5 — Kết thúc hỗ trợ

Sau khi chính sách, thông báo khách hàng và điều kiện vận hành hoàn tất, team sản phẩm xác nhận M117 và M118 hết hỗ trợ. Release records được cập nhật theo cơ chế support-ended của Broker.

Chỉ lúc này Pricing mới thử candidate P312 bỏ trường cũ. P312 được verify với tập consumer vẫn triển khai/hỗ trợ và qua deploy gate tương ứng. Nếu còn một consumer đối tác hợp lệ dùng `priceMinor`, contract removal vẫn phải hoãn.

**Kết quả mong muốn:** hệ thống chuyển giao diện API mà không buộc toàn bộ người dùng đổi client cùng một ngày, đồng thời có điểm kết thúc rõ ràng cho chi phí duy trì trường cũ.

## 16. Bài tập thực hành

### Đề bài

Bạn phụ trách Pricing Spring Boot provider và hai consumer:

- **Checkout Web:** C218 còn trong rolling deploy, C220 là phiên bản mới.
- **Checkout Mobile:** M117/M118 còn được hỗ trợ, M119 mới nhất.
- Provider candidate P310 định bỏ field `priceMinor`, chỉ giữ `unitPriceMinor`.

Pact cũ yêu cầu `priceMinor`, Pact mới yêu cầu `unitPriceMinor`.

### Phần A — Lập danh sách nghĩa vụ tương thích

1. Lập bảng mỗi consumer version, branch, environment, tình trạng deployed/released/supported, Pact content và lý do phải hoặc không phải kiểm tra.
2. Chỉ ra những version **không thể loại khỏi verification** chỉ vì đã có bản mới.
3. Tách riêng trường hợp M116 support-ended và giải thích vì sao còn một ít telemetry từ M116 không tự sửa trạng thái hỗ trợ.

### Phần B — Pact Broker và verification

4. Viết các lệnh minh họa ghi deployment C220, release M119 và support-ended M116; giải thích điều kiện thực tế trước khi chạy mỗi lệnh.
5. Thiết kế selectors ưu tiên deployed/released production cùng main branch, tránh chỉ chọn latest.
6. Chạy hoặc mô phỏng provider verification với P310 (chỉ field mới), ghi rõ Pact nào PASS/FAIL/missing.
7. Thay P310 bằng P311 (dual fields) và cập nhật ma trận kết quả.
8. Nêu cách dùng `can-i-deploy` cho Pricing candidate vào production và tình huống nào cần chặn do thiếu verification.
9. Giải thích vì sao pending Pact không được dùng để xem một FAIL với Mobile M117 đang được hỗ trợ như PASS.

### Phần C — Kế hoạch thay đổi API

10. Viết kế hoạch expand → migrate → contract bao gồm Web rolling deployment và Mobile long-lived release.
11. Định nghĩa các bằng chứng cần có trước khi bỏ `priceMinor`: inventory, owner phê duyệt, support-ended records, Pact verification và release gate.
12. Đưa ra phương án nếu khách hàng enterprise còn dùng một SDK Java rất cũ nhưng chưa có Pact do họ publish.
13. Thử rollback Pricing về P307 sau khi Mobile M120 đã phát hành; xác định điều kiện compatibility cần được kiểm tra trước rollback.
14. Đề xuất dashboard theo dõi: supported release count, deployed version count, số cặp thiếu verification, số cặp FAIL và tiến độ migrate.

**Tiêu chí hoàn thành:** bạn chỉ ra được chính xác tập consumer cũ còn nghĩa vụ, phát hiện được breaking change trước deploy bằng Pact verification, ghi nhận đúng vòng đời release/support, và không gỡ bỏ khả năng tương thích chỉ vì một consumer main branch đã nâng cấp.

## 17. Checklist trước khi xóa một API field hoặc endpoint cũ

- [ ] Đã xác định mọi consumer đang dùng API, kể cả Mobile, desktop, partner, SDK nhúng và kiosk.
- [ ] Có Pact hoặc bằng chứng contract thay thế cho những consumer nằm trong phạm vi hỗ trợ.
- [ ] Consumer version được gắn với build bất biến, không dùng `latest` làm version.
- [ ] Branch metadata không bị nhầm với trạng thái đã deploy.
- [ ] Deployment/release records của các môi trường liên quan đã được ghi và đối chiếu.
- [ ] Rolling/canary deployments không làm mất dấu các phiên bản đang cùng hoạt động.
- [ ] Mobile/desktop releases cũ còn được hỗ trợ vẫn được đưa vào selectors.
- [ ] Đã đánh giá đối tác chưa có khả năng publish Pact.
- [ ] Pending/WIP được dùng đúng mục đích, không che kết quả FAIL thực tế.
- [ ] Provider verification chạy implementation thật với provider state cô lập.
- [ ] Không còn cặp phiên bản bắt buộc nào FAIL hoặc thiếu bằng chứng.
- [ ] Đã có kế hoạch deprecation, thông báo và điều kiện chính thức cho end-of-support.
- [ ] Chỉ ghi `record-support-ended` sau quyết định hỗ trợ hợp lệ.
- [ ] Đã kiểm tra `can-i-deploy` của provider candidate với môi trường đích.
- [ ] Đã cân nhắc rollback provider và tương thích với consumer mới.
- [ ] Có giám sát lỗi client cũ và khả năng quay lại response có field cũ khi phát hành.

## Tổng kết

**Quản lý consumer cũ còn được triển khai hoặc còn được hỗ trợ** là vấn đề về **vòng đời phiên bản, nghĩa vụ sản phẩm và bằng chứng tương thích**, không chỉ là giữ lại lịch sử Git hoặc Pact mới nhất. Trong Pact Broker, cần phân biệt deployment của dịch vụ chạy trên hạ tầng với release của ứng dụng dài hạn như Mobile/desktop, đồng thời ghi nhận kết thúc hỗ trợ theo quy trình rõ ràng. Provider verification phải chọn các Pact thực sự liên quan đến môi trường và chính sách hỗ trợ; kết quả được gắn đúng consumer/provider versions và đánh giá bằng `can-i-deploy` trước phát hành. Với thay đổi phá vỡ API, chiến lược **expand → migrate → contract** cho phép giữ tương thích trong khi consumer cũ vẫn hoạt động, rồi loại bỏ phần legacy khi **đã có bằng chứng và phê duyệt** — không phải vì bản mới nhất của consumer đã chạy xanh.
