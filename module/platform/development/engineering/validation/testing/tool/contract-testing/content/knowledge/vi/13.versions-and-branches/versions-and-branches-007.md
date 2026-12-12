# Nguy cơ dùng latest hoặc định danh phiên bản không duy nhất

Trong kiểm thử hợp đồng theo hướng consumer (**consumer-driven contract testing**), một kết quả **PASS** chỉ có giá trị khi ta biết chính xác **phiên bản consumer nào đã công bố hợp đồng** và **phiên bản provider nào đã xác minh hợp đồng đó**. Nếu pipeline luôn lấy `latest` mà không xác định nhánh hoặc môi trường, hoặc nhiều build khác nhau cùng được ghi dưới một **version ID**, Pact Broker có thể lưu những bằng chứng khó diễn giải: test xanh nhưng không phải cho đúng các ứng dụng sẽ triển khai.

Đây là bài thuộc chương **Phiên bản và nhánh**, trong mô-đun Java/Spring sử dụng **Pact, Pact Broker và Spring Cloud Contract**. Trọng tâm là hai lỗi tưởng nhỏ nhưng có thể làm mất độ tin cậy của toàn bộ quy trình CI/CD:

1. **Dùng `latest` sai ngữ cảnh:** chọn hợp đồng “mới nhất” thay vì hợp đồng của phiên bản consumer **thực sự đang chạy hoặc dự kiến cùng tồn tại** với provider.
2. **Dùng định danh phiên bản không duy nhất:** gắn hai build có nội dung/hành vi khác nhau vào cùng một phiên bản Pacticipant, khiến bằng chứng verification và lịch sử triển khai không còn ánh xạ đáng tin cậy đến artifact.

> **Nguyên tắc:** Mỗi bản build cần được truy vết bằng một định danh phiên bản **ổn định, không mơ hồ và không được tái sử dụng cho artifact khác** trong phạm vi cùng Pacticipant. Mọi truy vấn tương thích phải nói rõ **version candidate** và **tập phiên bản đối tác liên quan đến môi trường đích**; `latest` chỉ là một cách chọn dữ liệu có điều kiện, không phải tên của một bản triển khai bất biến.

## 1. Một tình huống khiến pipeline “xanh” nhưng release rủi ro

Giả sử `checkout-service` gọi `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Bản `checkout-service 1.4.0` đang chạy production cần response:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

Nhóm checkout chuẩn bị `1.5.0` trên nhánh `main`, đổi sang field `amount`. Trong giai đoạn chuyển đổi, provider mới chỉ hỗ trợ `amount` nhưng đã bỏ `totalAmount`. Provider pipeline tải **Pact mới nhất từ main**, verify PASS, rồi đề xuất deploy `order-service 3.8.0`.

Vấn đề: **checkout 1.4.0 vẫn đang chạy production**, và consumer này vẫn cần `totalAmount`. Kiểm tra thành công với `checkout 1.5.0` **không chứng minh** tương thích với `checkout 1.4.0`.

Cùng lúc, nếu provider build `3.8.0` và một build thử nghiệm khác đều được publish verification dưới version `"latest"`, Pact Broker không còn cách đơn giản, đáng tin để phân biệt bằng chứng của chúng.

Hai lỗi này tác động lẫn nhau:

- Selector `latest` có thể lấy **sai consumer Pact**.
- Version ID `latest` có thể gắn **sai provider build** vào verification result.
- Lệnh kiểm tra trước deploy có thể đọc một tổ hợp thông tin không phản ánh thực tế.

Để tránh, cần hiểu **version**, **branch**, **environment**, **Pact content** và **verification** là những thứ liên quan nhưng không đồng nhất.

## 2. Các danh tính trong Pact Broker phải được phân biệt

| Đối tượng | Ví dụ | Câu hỏi mà nó trả lời |
|---|---|---|
| **Pacticipant** | `checkout-service` | Ứng dụng nào đang được định danh trong hệ sinh thái Pact? |
| **Consumer version** | `git-sha-a1b2c3...` | Bản build/code consumer nào đã phát hành Pact? |
| **Provider version** | `git-sha-d4e5f6...` | Bản build/code provider nào đã chạy verification? |
| **Pact content** | JSON request/response + matcher | Chính xác những kỳ vọng nào được công bố? |
| **Branch** | `main`, `release/1.4` | Version này thuộc dòng phát triển nào? |
| **Environment** | `test`, `staging`, `production` | Tập ứng dụng/versions nào đang được vận hành ở đây? |
| **Deployment record** | checkout `a1b2c3` deployed to production | Bản nào thực sự đã được triển khai? |
| **Verification result** | Provider `d4e5f6` PASS với Pact C-A | Bằng chứng tương thích áp dụng cho tổ hợp nào? |
| **Release record** | Library/client version được phát hành | Bản nào được phân phối nhưng có thể chưa được cài ở mọi nơi? |

**Nhánh `main` không phải là version.** **Môi trường `production` không phải một branch.** **`latest` không phải artifact identity.** Và `Pact content hash` không mặc nhiên thay thế định danh của ứng dụng consumer đã publish nó.

Ví dụ, hai phiên bản checkout có thể công bố cùng một Pact content vì thay đổi chỉ là UI. Ngược lại, cùng một nhánh có thể tạo nhiều Pact contents theo từng commit.

## 3. `latest` là lựa chọn tương đối, không phải một giá trị cố định

Từ “mới nhất” luôn cần trả lời thêm: **mới nhất theo tiêu chí nào?**

- Mới nhất được **publish** vào Broker?
- Mới nhất trên **branch `main`**?
- Mới nhất được publish với một **tag/selector cụ thể**?
- Mới nhất đã được **verify thành công**?
- Mới nhất đã **deploy production**?
- Mới nhất mà một hệ thống mobile/desktop **đã phát hành hoặc còn hỗ trợ**?

Các khái niệm này có thể chỉ tới **những bản khác nhau**.

### Dòng thời gian ví dụ

| Thời điểm giả định | checkout version | Branch | Trạng thái |
|---|---|---|---|
| T1 | `c101` | `main` | Deploy production |
| T2 | `c102` | `main` | Publish Pact nhưng chưa deploy |
| T3 | `f777` | `feature/new-checkout` | Publish Pact thử nghiệm |
| T4 | `c103` | `main` | Build candidate, chưa verify đủ |

Nếu hỏi “latest overall” theo thời điểm publish, một selector có thể gặp `f777` hoặc `c103` tùy thứ tự và cách lọc. Nếu hỏi “latest main”, có thể chọn `c103`. Nếu hỏi “deployed production”, câu trả lời hiện là `c101`.

**Chỉ `c101` phản ánh checkout đang chạy production** theo ví dụ. Không thể thay thế nó bằng `c103` chỉ vì `c103` mới hơn.

## 4. Nguy cơ thứ nhất: lấy Pact mới nhất từ sai nhánh

Giả sử nhóm consumer thử nghiệm response JSON mới ở `feature/change-price-field`. Pact mới đã được publish lên Broker để đội provider có thể kiểm tra trước.

```text
main:
  checkout c101 -> field totalAmount

feature/change-price-field:
  checkout f777 -> field amount
```

Nếu provider verification được cấu hình chọn **latest bất kể branch**, nó có thể kiểm tra Pact `f777` thay vì `c101`.

Hậu quả:

1. Provider build có thể **PASS với feature Pact** nhưng **FAIL với production consumer**.
2. Một lỗi trên feature chưa hoàn thiện có thể làm provider CI đỏ dù nó không liên quan đến phiên bản đang cần duy trì.
3. Kết quả test thay đổi chỉ vì ai đó publish Pact mới, dù commit provider **không đổi**.
4. Người đọc khó tái hiện: lần chạy lại cùng job có thể lấy tập Pact khác.

**Cách khắc phục:** Chọn Pact theo **mục đích**. Đối với provider CI trên main, có thể cần Pact từ các consumer versions deployed/released và thêm latest ở branch main để phát hiện yêu cầu mới. Đối với quyết định deploy production, lấy bằng chứng phù hợp với các **consumer versions thực tế** ở môi trường đích.

## 5. Nguy cơ thứ hai: latest main không đồng nghĩa latest production

Một bước cải tiến thường thấy là: “không dùng latest tổng quát nữa, chỉ lấy latest trên main”.

Điều này hữu ích để giảm nhiễu từ feature branches, nhưng **chưa đủ để xác nhận tương thích production**:

```text
checkout c101  [main, deployed production]
checkout c102  [main, Pact published, not deployed]
checkout c103  [main, newest Pact, not deployed]
```

Provider `order p204` verify PASS với `checkout c103`.

Có thể kết luận gì?

- **Có:** p204 đã đáp ứng Pact content do c103 công bố, trong phạm vi verification.
- **Chưa có:** p204 đáp ứng Pact của checkout c101 đang chạy production.
- **Chưa có:** checkout c103 có thể triển khai ngay với provider production hiện tại.
- **Chưa có:** mọi client cũ đã biến mất.

Khi chuẩn bị deploy, công cụ kiểm tra tương thích cần xem **đích triển khai** và **phiên bản thực tế của counterpart**, không chỉ chọn bản mới nhất ở main.

## 6. Nguy cơ thứ ba: latest tạo “đầu vào chuyển động” (moving target)

Một pipeline provider bắt đầu lúc 09:00 và chọn latest Pact. Trong khi test đang chạy, consumer publish một Pact mới lúc 09:02.

Tùy cách pipeline tải tài liệu và thời điểm từng bước chạy, cùng một cấu hình lệnh có thể sử dụng **tập Pact khác nhau ở hai lần chạy**:

```text
Run 1:
  provider commit P-204
  selected Pact: checkout C-101
  result: PASS

Run 2:
  provider commit P-204 (không đổi)
  selected Pact: checkout C-102
  result: FAIL
```

Nếu chỉ ghi “provider P-204 failed on retry”, nhóm khó phân biệt:

- Code provider có thay không?
- Bộ Pact được chọn có thay không?
- Hợp đồng consumer mới có bổ sung yêu cầu không?
- Lỗi là regression hay một expectation mới?

Một pipeline tái hiện được nên lưu **danh sách Pact đã chọn**, consumer version, Pact content identity khi công cụ cung cấp, provider version và kết quả từng verification. Việc dùng latest trong một selector để lấy dữ liệu mới là lựa chọn có chủ đích, nhưng cần **truy vết selection outcome** của lần chạy.

## 7. Khi nào latest vẫn hữu ích?

Không cần cấm tuyệt đối các selector latest. Chúng có vai trò hợp lý:

- **Phản hồi sớm:** provider CI chạy thêm Pact mới nhất ở main của từng consumer để nhìn thấy yêu cầu mới.
- **Hỗ trợ phát triển:** một feature branch có thể xác minh Pact mới nhất của counterpart branch tương ứng.
- **Khám phá:** xem Pact content mới xuất hiện gần đây và chuẩn bị thay đổi provider.
- **WIP Pact:** cơ chế chọn thêm hợp đồng đang phát triển theo khả năng Pact Broker, để provider thấy sự khác biệt sớm.

Nhưng đó là **bài kiểm tra hướng tới tương lai**, không thay bằng chứng cho phiên bản deployed.

Một cấu hình hữu ích thường có hai nhóm dữ liệu:

1. **Pact từ consumer versions đang deployed/released** trong môi trường cần bảo vệ.
2. **Pact mới nhất ở những branch liên quan** để phát hiện thay đổi sắp tới.

Các nhóm Pact có thể chồng lấn. Cần để công cụ và pipeline giải thích đúng verification, pending/WIP và kết quả triển khai, tránh coi mọi failure của một Pact mới chưa deployed là cùng loại với phá vỡ một consumer đang chạy.

## 8. Nguy cơ thứ tư: version ID `latest` bị tái sử dụng cho nhiều build

Một lỗi đặc biệt nghiêm trọng là publish nhiều build **dưới cùng một version ID**:

```text
checkout-service build từ commit c101 -> version = "latest"
checkout-service build từ commit c102 -> version = "latest"
checkout-service build từ commit c103 -> version = "latest"
```

Trong Pact Broker, version là cách định danh **một phiên bản của pacticipant**. Việc tái sử dụng cùng tên cho nhiều build có hành vi hoặc Pact khác nhau phá vỡ giả định rằng phiên bản ấy có thể được nhận diện nhất quán.

Hậu quả có thể gồm:

- Khó xác định Pact content hiện đang gắn với ID đó và lịch sử thay đổi ra sao.
- Không thể biết verification được publish cho build nào chỉ bằng version ID.
- Truy vết sự cố production trở nên mơ hồ.
- Những quan hệ branch/environment và kết quả verification có thể bị hiểu sai khi tái sử dụng tên.
- Pipeline có thể xem kết quả đã publish cho một build là bằng chứng của một build khác nếu không kiểm tra provenance.

**Không coi `latest`, `main`, `develop`, `staging` hoặc `production` là định danh version ứng dụng.** Chúng là **nhãn lựa chọn/nhánh/môi trường**, không phải tên duy nhất của bản build.

## 9. Phân biệt trùng version ID với trùng Pact content

Có hai hiện tượng rất khác nhau:

**Tình huống A — Hai consumer versions, cùng Pact content:**

```text
checkout version c101 -> Pact content HASH-X
checkout version c102 -> Pact content HASH-X
```

Đây thường **không phải lỗi**. Code consumer có thể sửa UI nhưng không thay đổi giao diện HTTP. Hai versions riêng biệt có thể có cùng hợp đồng.

**Tình huống B — Hai bản build khác nhau, cùng version ID:**

```text
checkout build từ c101 -> version "1.4.0"
checkout build từ c102 -> version "1.4.0"
```

Đây là **vấn đề định danh** nếu hai build khác nhau về code/hành vi và ID `1.4.0` được sử dụng như dấu hiệu duy nhất để quản lý Pact/deployment. Ngay cả khi Pact content vô tình giống nhau, audit provenance vẫn thiếu rõ ràng.

**Kết luận:** Được phép có **nhiều version trỏ đến cùng nội dung Pact**, nhưng không nên để **một version trỏ đến nhiều bản build thực sự khác nhau**.

## 10. Version duy nhất trong phạm vi nào?

Thông thường, một **Pacticipant** có namespace phiên bản của riêng mình:

```text
checkout-service version abc123
order-service    version abc123
```

Không nhất thiết sai nếu hai pacticipants khác nhau có cùng chuỗi version, vì tên pacticipant phân biệt chúng. Nhưng với **cùng một pacticipant**, ID phải xác định được một bản release/build có provenance rõ.

Điểm cần quyết định khi thiết kế monorepo:

- Một repository có thể chứa nhiều services và tất cả cùng dùng một Git commit SHA.
- Nếu `checkout-service` và `order-service` là hai pacticipants riêng, cùng SHA vẫn có thể có ý nghĩa “cùng revision monorepo”.
- Nếu **một service được build lại từ cùng commit với dependency hoặc cấu hình khác**, SHA của source chưa chắc xác định duy nhất **artifact** được triển khai.
- Khi đó, cần thêm build identifier/artifact digest hoặc bảo đảm build reproducible để mã revision tương ứng chính xác với artifact.
- Nếu một service phát hành nhiều biến thể tương thích khác nhau dưới cùng pacticipant version, cần xác định có nên tách deployment identities hay bổ sung định danh build.

**Tiêu chuẩn thực tế:** Version string phải cho phép đội phát triển truy ra **chính xác artifact, commit, cấu hình build và pipeline run** đã publish Pact hoặc verification.

## 11. Những cách đặt version thường gặp

| Cách đặt version | Ví dụ | Nhận xét |
|---|---|---|
| `latest` | `latest` | **Không an toàn** làm identity bất biến |
| Tên branch | `main` | Không duy nhất theo commit; là metadata branch |
| Chỉ SemVer, release bất biến | `1.4.2` | Có thể phù hợp nếu cấm tái sử dụng tag và đảm bảo một release → một artifact |
| Full Git commit SHA | `8a27f4...` | Tốt khi build tương ứng commit, provenance rõ |
| Short SHA | `8a27f4b` | Dễ đọc nhưng có rủi ro collision và copy nhầm; phải cân nhắc phạm vi |
| SemVer + build/commit | `1.4.2+build.681.sha.8a27f4b` | Dễ đọc và truy vết hơn nếu công cụ giữ nguyên toàn chuỗi |
| CI run/build number toàn cục | `build-10482` | Phù hợp nếu thực sự unique và truy ra source/artifact |
| Docker image digest | `sha256:...` | Xác định artifact container theo digest, nhưng cần quy ước nếu có nhiều image/platform |
| Timestamp | `20261212-104500` | Có thể trùng giữa các job hoặc sai clock; không đủ nếu dùng một mình |
| `SNAPSHOT` tái sử dụng | `1.5.0-SNAPSHOT` | Thường là nhãn biến thiên, không phù hợp làm identity duy nhất nếu nhiều build |
| Maven version + commit | `1.5.0-SNAPSHOT-c101...` | Có thể dùng nếu mỗi build khác được gắn ID khác |

**Không có công thức bắt buộc duy nhất cho mọi tổ chức**. Điều kiện quan trọng là **không mơ hồ**, **không tái sử dụng** cho code/artifact khác và **được truyền nhất quán** qua consumer publish, provider verification, deployment/release tracking.

## 12. Full Git SHA có giải quyết mọi vấn đề không?

**Full commit SHA** thường là lựa chọn tốt trong CI vì nó ổn định theo revision và hiếm khi va chạm theo nghĩa vận hành thực tế. Nhưng vẫn phải xem build model.

Giả sử từ commit `c101` tạo hai artifact:

- Build A dùng JDK và dependency lock được duy trì.
- Build B tái build sau khi dependency bên ngoài thay đổi hoặc dùng build flags khác.

Nếu hai artifact có thể khác hành vi mà vẫn mang cùng source commit SHA, **SHA không còn phân biệt được artifact**. Có thể giải quyết bằng:

- Build reproducible cùng dependency pinning.
- Gắn thêm build run ID nếu cần.
- Ghi artifact digest vào provenance.
- Đảm bảo test, publish verification và deploy sử dụng **cùng artifact**, không build lại sau khi test.
- Có cơ chế ngăn việc publish cùng version cho build không tương ứng.

Với một pipeline có commit SHA ổn định và artifact không bị rebuild khác nhau, dùng SHA là phương án thực dụng.

## 13. SemVer chỉ an toàn khi release tag là bất biến

`1.4.0` hoặc `3.8.0` dễ hiểu đối với người vận hành, nhưng chỉ đáng tin nếu:

1. Một release version được tạo **một lần** cho một artifact identity.
2. Git tag/version không bị force-move rồi build lại dưới tên cũ.
3. Registry không cho ghi đè artifact mà pipeline coi là immutable.
4. Provider verification publish với đúng artifact của release đó.
5. Deployment tracking ghi version của artifact thực sự đã triển khai.

Ví dụ nguy hiểm:

```text
T1: release 3.8.0 từ commit p301 -> PASS
T2: sửa nhanh từ commit p302, giữ tên 3.8.0 -> chưa verify
T3: deploy artifact p302 nhưng Broker vẫn nhận version 3.8.0
```

Bằng chứng PASS tại T1 không tự động áp dụng cho artifact của T2. **Không nên sửa release in-place**; tạo một version/release mới hoặc một build identity mới.

## 14. Lỗi publish cùng version từ hai nhánh khác nhau

Giả sử CI đặt:

```text
PACT_VERSION = 1.5.0-SNAPSHOT
```

cho cả `main` và `feature/payment-redesign`. Cả hai job publish Pact dưới cùng một version ID.

```mermaid
flowchart LR
    M["main commit c101"] --> V["version 1.5.0-SNAPSHOT"]
    F["feature commit f777"] --> V
    V --> B["Pact Broker"]
    B --> Q["Không truy ra một build duy nhất"]
```

Ngay cả nếu Broker lưu branch metadata, **cùng một version ID không nên đại diện cho hai code revisions khác nhau**. Branch là thuộc tính cho biết nguồn phát triển, không phải cơ chế biến một version dùng chung thành hai identities khác nhau.

### Cách an toàn hơn

```text
main commit c101    -> version c101-full-sha, branch main
feature commit f777 -> version f777-full-sha, branch feature/payment-redesign
```

Nếu cùng commit thuộc nhiều branches, có thể giữ **một version ID** liên kết cùng code identity với nhiều branch records theo khả năng Broker. Không cần tạo hai identities giả chỉ vì cùng commit được nhìn từ hai nhánh; điểm quan trọng là version phải **không mâu thuẫn với artifact identity**.

## 15. Một sai lầm khác: consumer publish đúng version, provider verify sai version

Giả sử consumer publish chính xác:

```text
checkout-service version c101 -> Pact C-A
```

Nhưng provider CI chạy artifact `p302` và cấu hình:

```properties
pact.provider.version=p301
pact.verifier.publishResults=true
```

Trong những phiên bản Pact JVM sử dụng các property này, verification result có thể được publish dưới **provider version p301** dù build đang chạy là **p302**.

Hậu quả:

- Broker nhận một bằng chứng sai danh tính.
- Matrix có thể hiển thị PASS của `p301` trong khi code được test là `p302`.
- `can-i-deploy` cho `p302` có thể báo thiếu bằng chứng, dù job p302 đã chạy.
- `can-i-deploy` cho p301 có thể đọc dữ liệu mà p301 không hề tạo.

**Giải pháp:** Tự động lấy version từ **artifact/build provenance của chính job**, không dùng giá trị copy-paste trong file test. Kiểm tra provider test, publish results và deployment đều gắn đúng identity.

## 16. Dấu hiệu nhận biết version ID bị dùng sai

| Dấu hiệu | Nguyên nhân khả dĩ | Rủi ro |
|---|---|---|
| Nhiều commit khác nhau có cùng `consumerVersion` | Dùng `latest`, branch hoặc SNAPSHOT làm version | Pact không truy được build nguồn |
| Provider PASS local nhưng Broker báo missing | Publish dưới sai provider version hoặc publish thất bại | Thiếu bằng chứng đúng candidate |
| Cùng version ID xuất hiện ở nhiều CI run với artifact digest khác nhau | Version bị tái sử dụng | Verification provenance không đáng tin |
| Re-run job cùng commit, kết quả Pact khác dù provider không đổi | Selector latest lấy Pact mới | Đầu vào kiểm thử chuyển động |
| Test xanh nhưng production consumer lỗi | Chỉ verify latest main, bỏ consumer deployed | Thiếu cạnh tương thích quan trọng |
| Feature Pact làm provider main pipeline đỏ bất ngờ | Selector quá rộng, không có branch policy | Nhiễu và khó phân loại rủi ro |
| `can-i-deploy` trả kết quả khó hiểu sau release | Deployment record sai version hoặc version reused | Truy vấn sai tập phiên bản |
| “Latest” trong UI khác “latest deployed” | Tiêu chí latest khác nhau | Đưa ra quyết định từ sai dữ liệu |

Trước khi sửa matcher hay code provider vì một FAIL, cần biết **đúng version và Pact content** nào đã được verify. Nguyên nhân đôi khi là lựa chọn đầu vào, không phải một breaking change thực sự.

## 17. Công bố Pact với version và branch rõ ràng

Một ví dụ theo kiểu Pact Broker CLI trong CI:

```bash
# Các biến được CI cung cấp từ commit/build thật.
PACTICIPANT_VERSION="$CI_COMMIT_SHA"
BRANCH_NAME="$CI_COMMIT_REF_NAME"

pact-broker publish ./pacts \
  --consumer-app-version "$PACTICIPANT_VERSION" \
  --branch "$BRANCH_NAME" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
```

Đây là **ví dụ minh họa**, không phải lệnh đang thực thi. Tên biến CI và CLI flags có thể thay đổi giữa các hệ CI và phiên bản Pact Broker CLI. Nếu Broker yêu cầu authentication, truyền token qua **CI secret**/biến môi trường hoặc cấu hình an toàn, không đưa token thật vào repository.

Những bảo đảm mà pipeline cần cung cấp:

1. `CI_COMMIT_SHA` phải ứng với đúng revision mà consumer test đã chạy.
2. Consumer Pact files đến từ **kết quả test của chính revision đó**.
3. Không dùng `PACTICIPANT_VERSION="latest"`.
4. Ghi branch name đúng ngữ cảnh (merge request, detached HEAD, release tag).
5. Đảm bảo bước publish chỉ chạy khi Pact test và artifact generation thực sự hoàn tất.
6. Nếu cùng version được publish lại, nội dung có đúng cùng artifact/provenance hay không phải được kiểm soát.

### Vì sao không dùng timestamp của giờ publish?

Giả sử cùng commit được publish lần đầu lúc 09:00 và chạy lại job lúc 09:05. Nếu mỗi lần tự tạo một “application version” bằng timestamp, Broker sẽ thấy **hai consumer versions** dù code không đổi. Điều này không nhất thiết làm sai matching logic, nhưng gây nhiễu lịch sử, khó liên kết deployed artifact và khiến việc tìm version theo commit phức tạp.

Nếu dùng timestamp như một thành phần của build identity, cần bảo đảm artifact thật cũng mang identity đó. Không tạo version mới chỉ vì một bước publish được retry.

## 18. Giữ version nhất quán ở producer/provider pipeline

Với Pact JVM provider verification trong Java/Spring, một pipeline thường:

- Checkout/khôi phục **đúng source revision**.
- Build artifact với **version xác định**.
- Chạy provider verification với các Pact selected phù hợp.
- Publish verification dưới **version của artifact đang test**.
- Dùng cùng version để gọi `can-i-deploy` và ghi deployment sau release.

Ví dụ cấu hình mang tính minh họa:

```properties
pact.provider.version=REPLACE_WITH_ACTUAL_BUILD_VERSION
pact.verifier.publishResults=true
```

Trong CI, nên truyền property bằng cấu hình runtime hoặc lệnh build thay vì commit một chuỗi cố định vào source. Ví dụ về mặt ý tưởng:

```bash
./gradlew test \
  -Dpact.provider.version="$BUILD_IDENTITY" \
  -Dpact.verifier.publishResults=true
```

Lệnh chỉ minh họa cách truyền giá trị; chi tiết Gradle/JVM system properties và Pact JVM version cần được cấu hình phù hợp với task thực. Nếu Gradle test process không nhận property của invocation, kết quả có thể publish sai hoặc không publish.

**Kiểm soát identity:** Giá trị `BUILD_IDENTITY` phải đồng nhất với tên phiên bản sẽ đem đi hỏi `can-i-deploy` và record deployment. Không dùng một giá trị trong test, một giá trị khác trong Docker tag rồi không có ánh xạ rõ ràng.

## 19. Ma trận ví dụ cho thấy lỗi latest tạo quyết định sai

Ta có hai phiên bản checkout và hai phiên bản order:

| Consumer version / Pact | order p301 | order p302 |
|---|---|---|
| checkout c101 / Pact C-A | PASS | **FAIL** |
| checkout c102 / Pact C-B | PASS | **PASS** |

Giả sử:

- `checkout c101` vẫn đang chạy production.
- `checkout c102` mới được publish từ main, chưa deploy.
- `order p302` là candidate deploy production.

Nếu provider job chọn **latest main** = c102, nó có thể nhìn thấy **PASS** và cho rằng p302 ổn. Nhưng nếu `c101` còn hoạt động, **p302 FAIL với C-A** — một rủi ro thực tế.

Nếu cả c101 và c102 đang chạy đồng thời trong rolling migration, cần tương thích với **cả hai**. Không thể chọn một bản “latest” duy nhất đại diện cho tất cả active consumers.

**Tập consumer cần hỗ trợ là dữ liệu vận hành**, không phải chỉ là kết quả tìm version mới nhất theo ngày publish.

## 20. Ma trận bị nhiễu nếu hai provider builds cùng version

Giả sử pipeline vi phạm quy ước:

```text
provider p301, code A -> publishes verification as "3.8.0"
provider p302, code B -> publishes verification as "3.8.0"
```

Bản code A hỗ trợ field `totalAmount`; bản B bỏ field ấy. Một người nhìn Matrix chỉ thấy:

```text
checkout c101  ↔ order "3.8.0"  -> đã từng PASS/FAIL
```

Nhưng câu hỏi quan trọng không thể trả lời bằng version string ấy:

- **PASS** thuộc build A hay B?
- Artifact production đang sử dụng build nào?
- Nếu đã rollback, kết quả nào tương ứng bản rollback?
- Nếu CI publish thêm verification, có đang ghi đúng provenance không?

Mô hình của Broker và cách xử lý các kết quả trùng version có thể khác theo phiên bản/cấu hình; không cần dự đoán chính xác nó sẽ overwrite, reject hay giữ những record nào để thấy **bài toán định danh đã sai ngay từ đầu**.

Biện pháp chuẩn: Không dùng cùng version cho hai artifacts khác nhau; dùng release version mới hoặc build identity duy nhất, và ghi lại provenance.

## 21. Đánh giá deploy bằng `can-i-deploy` với version bất biến

Ví dụ provider candidate `p302` muốn vào production:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

Trong đó `PROVIDER_VERSION` là **identity của artifact vừa verify**, không phải `latest` và không phải tên branch. Cần cấu hình Broker URL/token đúng theo CLI đang dùng.

Một số tình huống:

| Đầu vào | Tình trạng | Cách hiểu |
|---|---|---|
| p302 với consumer production c101: PASS | Đủ bằng chứng của cạnh đó | Có thể tiếp tục xét các cạnh/kiểm tra khác |
| p302 với c101: FAIL | Không tương thích theo verification | Phải giải quyết trước khi triển khai theo chính sách |
| p302 với c101: MISSING | Chưa có bằng chứng | Cần verification và publish |
| p302 chỉ PASS với c102 latest main | Không chứng minh tương thích với c101 | Phải kiểm tra c101 nếu còn active |
| p302 được test nhưng publish thành p301 | Matrix cho p302 có thể thiếu bằng chứng | Sửa identity và publish đúng version |

**can-i-deploy không tự chạy Pact provider tests.** Nó truy vấn bằng chứng đã có trong Broker cho những tổ hợp liên quan. Vì thế một lỗi version identity có thể làm câu trả lời sai hoặc không đầy đủ dù unit test và contract test có thực sự chạy.

## 22. Branch và environment có nhiệm vụ khác nhau

`branch = main` nói rằng version thuộc một dòng code. `environment = production` nói rằng version được deploy/release trong ngữ cảnh vận hành.

Ví dụ:

```text
checkout c101:
    branch: main
    deployed: production

checkout c102:
    branch: main
    deployed: staging

checkout f777:
    branch: feature/price-format
    deployed: none
```

Nếu chuẩn bị deploy provider vào production, c101 là counterpart cần xem xét; nếu deploy vào staging, c102 có thể là counterpart tương ứng. Khi dùng can-i-deploy, công cụ cần thông tin **recorded deployment/release** chính xác.

Không nên gắn nhãn “branch production” rồi coi là đồng nghĩa “đang deploy production” nếu công cụ thực sự quản lý environment qua deployment records. Tên branch/tag chỉ là **metadata của version**, không thể thay sự kiện deploy.

## 23. Ghi nhận deployment sau khi bản thực đã chạy

Một lệnh mẫu của Pact Broker CLI:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production
```

**Thứ tự đề xuất:**

1. Build một artifact có identity bất biến.
2. Chạy provider verification đúng artifact/version.
3. Publish verification results đúng provider version.
4. Gọi `can-i-deploy` cho candidate vào production.
5. Triển khai artifact thực tế.
6. **Sau khi triển khai thành công**, record deployment với **chính version ấy**.

Nếu dùng `record-deployment` trước khi deploy thành công, Broker có thể coi một version chưa chạy là active. Nếu quên record-deployment sau khi deploy, Broker có thể vẫn dùng version cũ để đánh giá những release sau.

Với ứng dụng nhiều replicas/blue-green/canary, việc ghi nhận môi trường cần phản ánh **những versions cùng tồn tại** theo quy trình Broker và chính sách vận hành, không giả định rollout là nguyên tử.

## 24. Sai lệch trong rolling deploy và rollback

Khi phát hành provider p302, một khoảng thời gian có thể có cả:

```text
order p301 -> 70% traffic
order p302 -> 30% traffic
```

Nếu checkout c101 cần field cũ, p302 không tương thích có thể gây lỗi cho **30% request**. Không thể nói “production chỉ có p301” trong lúc rollout đang diễn ra.

Tương tự, khi rollback từ p302 về p301, cần chắc chắn:

- Artifact p301 thực sự là bản cũ đã verify.
- Version identity p301 chưa bị tái sử dụng cho một rebuild khác.
- Contract và schema của consumer đang chạy vẫn tương thích với p301.
- Deployment tracking được cập nhật theo thực tế rollback.

**Version bất biến** làm rollback có thể truy vết; nhãn `latest` hoặc Docker tag mutable khiến câu hỏi “đang rollback về cái gì?” trở nên mơ hồ.

## 25. Latest trong Docker và Pact latest: hai bẫy khác nhau

`docker.io/example/order-service:latest` là một **image tag có thể di chuyển**. `latest` trong Pact selector là một **cách chọn Pact version** theo tiêu chí nhất định. Chúng có điểm chung là **không phải định danh bất biến**, nhưng không phải cùng một cơ chế.

Bảng so sánh:

| `latest` ở đâu? | Nó có thể đổi khi nào? | Nguy cơ |
|---|---|---|
| Docker image tag | Khi registry tag được gán cho digest khác | Triển khai artifact khác dưới cùng tag |
| Pact selector latest | Khi consumer publish version/Pact thỏa selector | Verification đầu vào đổi theo thời gian |
| CI environment variable `VERSION=latest` | Mỗi build cùng tái sử dụng string | Verification không phân biệt builds |
| UI “latest verification” | Khi có run mới | Người đọc nhầm run mới nhất với kết quả của candidate |
| Git branch `main` | Khi có commit/push mới | Checkout branch không xác định một revision |

Một pipeline tốt thường sử dụng **cả Git SHA và image digest** để truy vết code và artifact. Nếu deploy bằng tag tiện dụng, ít nhất cần ghi digest thực và ánh xạ đúng đến version đã verify.

## 26. Không dùng “latest successful verification” thay cho candidate hiện tại

Giả sử:

```text
order p301 -> verify PASS at 09:00
order p302 -> build at 10:00, chưa verify
```

Giao diện có thể vẫn hiện một verification PASS mới nhất của order, nhưng đó là kết quả cho **p301**, không phải p302.

Một lỗi CI:

```text
if (broker_has_any_recent_success_for_order_service) {
    deploy(order_p302);
}
```

Logic này sai vì không kiểm tra **candidate provider version cụ thể** và **counterpart versions**. Cần hỏi:

```text
Can order-service p302 deploy to production
with the versions currently deployed or otherwise required there?
```

Tương tự, “latest successful consumer Pact” có thể bỏ qua Pact mới đang yêu cầu thay đổi của provider. Không chọn hợp đồng chỉ vì nó cho kết quả xanh.

## 27. Pending/WIP có làm latest an toàn hơn không?

**Pending pacts** và **WIP pacts** giúp phối hợp giữa các nhóm khi có Pact mới. Chúng không giải quyết được lỗi định danh hoặc dùng latest sai đích.

- **WIP** có thể đưa thêm Pact mới vào quá trình provider verification để phát hiện yêu cầu sớm theo cách Broker hỗ trợ.
- **Pending** có thể cho phép một verification thất bại của hợp đồng mới không làm đỏ build provider trong một số workflow.
- **Pending failure vẫn là verification failure về tương thích**, không biến thành PASS.
- `can-i-deploy` cần đủ bằng chứng tương thích giữa các versions được triển khai/cân nhắc.
- Nếu tất cả provider builds đều publish dưới `"latest"`, pending/WIP không thể xác định chính xác artifact nào đã được xác minh.

Dùng WIP/latest để **mở rộng tầm quan sát**; dùng version identity và deployment data để **ra quyết định release**.

## 28. Cách xử lý một Pact mới từ feature branch

Giả sử `checkout-service` trên `feature/add-discount` publish hợp đồng thêm field `discountAmount`. Provider chưa có field đó.

Cách phối hợp hợp lý:

1. Consumer publish Pact mới với **version của commit feature**, branch metadata chính xác.
2. Provider CI có thể chọn Pact feature/WIP để nhận biết yêu cầu mới sớm.
3. Verification thất bại được phân loại là **thay đổi đang phát triển**, không tự đồng nhất với phá vỡ production.
4. Provider implement field mới, vẫn giữ các field mà consumer deployed đang cần.
5. Consumer/Provider cùng chạy verification với các Pact versions liên quan.
6. Chỉ đưa candidate lên production khi can-i-deploy có bằng chứng phù hợp với environment.
7. Theo dõi deployment thực sự, không chỉ merge feature vào main.

Cách xử lý **không phù hợp** là đổi `latest` hoặc ép dùng một version name chung, rồi bỏ qua việc chọn đúng các Pact của consumer production.

## 29. Quy ước version cho monorepo Java/Spring

Một monorepo có thể chứa:

```text
repo/
  checkout-service/
  order-service/
  payment-service/
```

Nếu ba modules cùng build từ commit `abcdef...`:

| Pacticipant | Version đề xuất | Ghi chú |
|---|---|---|
| checkout-service | `abcdef...` | Dùng commit identity nếu artifact build nhất quán |
| order-service | `abcdef...` | Cùng version string vẫn ổn vì pacticipant khác |
| payment-service | `abcdef...` | Cùng nguyên tắc |

Trong trường hợp mỗi service có pipeline độc lập, các builds có thể phát sinh từ cùng commit nhưng khác dependency/runtime configuration. Khi cần, dùng:

```text
checkout-service version = abcdef-build1042
order-service version    = abcdef-build1043
payment-service version  = abcdef-build1044
```

Chọn quy ước dựa trên **đơn vị có thể triển khai độc lập** và khả năng truy ra artifact.

Một số tổ chức dùng Git SHA làm version Pact, nhưng release artifact theo SemVer. Điều đó có thể ổn **nếu có ánh xạ đáng tin** từ `Pact version ↔ commit ↔ artifact version/digest` và bước can-i-deploy dùng **chính Pact version** đã được verify.

## 30. Nếu phát hiện version đã bị tái sử dụng, nên làm gì?

Giả sử đã có hai build khác nhau được publish dưới `order-service 3.8.0`. Không nên vội giả định chỉ cần chạy lại can-i-deploy sẽ sửa lịch sử.

Hướng xử lý an toàn:

1. **Dừng tái sử dụng ID** trong pipeline; khóa quy ước build/version.
2. Xác định chính xác những artifacts, commits và CI runs đã dùng ID `3.8.0`.
3. Tách một **version identity mới, không mơ hồ** cho candidate đang cần phát hành.
4. Chạy lại provider verification bằng **artifact tương ứng version mới**, với các Pact liên quan.
5. Publish kết quả verification dưới đúng version identity mới.
6. Gọi can-i-deploy trên version mới và environment thực.
7. Nếu đã triển khai artifact, điều chỉnh deployment/release tracking theo **thực tế** bằng quy trình an toàn.
8. Ghi nhận giới hạn của những evidence trước đó; không tự “chuyển” PASS của build cũ thành PASS cho build mới nếu chưa test.
9. Xem xét việc dọn dữ liệu/version records qua quy trình quản trị của Broker nếu thật sự cần, nhưng không phá lịch sử không kiểm soát.

**Nguyên tắc khôi phục:** Khi provenance đã mơ hồ, hãy **tạo lại bằng chứng kiểm thử đúng artifact** thay vì suy đoán dựa trên các record bị gắn nhầm.

## 31. Kiểm tra tự động để ngăn version rỗng hoặc thiếu duy nhất

Các lỗi thường đến từ pipeline “fail open”: nếu CI không có SHA thì tự dùng `latest`.

Ví dụ ý tưởng bash:

```bash
# Minh họa chính sách kiểm tra, không phải script được chạy ở bài này.
if [ -z "$BUILD_IDENTITY" ]; then
  echo "Missing build identity" >&2
  exit 1
fi

if [ "$BUILD_IDENTITY" = "latest" ] ||
   [ "$BUILD_IDENTITY" = "main" ] ||
   [ "$BUILD_IDENTITY" = "SNAPSHOT" ]; then
  echo "Mutable build identity is forbidden" >&2
  exit 1
fi
```

Các điều kiện trên chỉ bắt một số giá trị sai phổ biến, không tự chứng minh unique tuyệt đối. Một pipeline hoàn chỉnh còn nên:

- Bảo đảm ID lấy từ **commit/build thực tế**, không tự do nhập.
- Có quy tắc không ghi đè artifact/version sau publish.
- Lưu source SHA, build ID, image digest và Pact version trong release manifest/log.
- Nếu publish lại cùng ID, xác minh nó thực sự chỉ là **retry của cùng artifact**.
- Liên kết provider verification result và can-i-deploy với cùng identity.
- Cảnh báo khi danh tính được sử dụng trong deploy khác danh tính trong verification.
- Theo dõi các Pact versions đã chọn khi có selector latest.

Đừng tạo “bản duy nhất” bằng UUID ngẫu nhiên tại **mỗi bước CI** nếu các bước build, verify, deploy cần dùng cùng identity. ID phải được tạo/nhận **một lần** rồi truyền nhất quán trong toàn bộ pipeline.

## 32. Ví dụ pipeline kiểm soát provenance từ đầu đến cuối

Giả sử một provider build có:

```text
service:       order-service
sourceCommit:  p302-full-git-sha
buildRunId:    10482
imageDigest:   sha256:65fe...
pactVersion:   p302-full-git-sha-build10482
branch:        main
environment:   production (mục tiêu)
```

Pipeline hợp lý:

```mermaid
flowchart TD
    A["Checkout đúng commit"] --> B["Build một artifact bất biến"]
    B --> C["Xác định BUILD_IDENTITY"]
    C --> D["Chạy Pact provider verification"]
    D --> E["Publish verification với BUILD_IDENTITY"]
    E --> F["can-i-deploy: version + production"]
    F --> G{"Tương thích đủ bằng chứng?"}
    G -->|Có| H["Deploy chính artifact đã test"]
    G -->|Không/Thiếu| I["Sửa hoặc verify thêm"]
    H --> J["record-deployment: cùng BUILD_IDENTITY"]
```

Quan trọng:

- **Consumer pipeline** cũng publish Pact với identity duy nhất của consumer build.
- Provider test phải chạy trên bản provider tương ứng artifact sẽ triển khai, tránh “test source A, deploy artifact B”.
- Nếu có re-build trong quá trình deploy, phải chứng minh artifact tương đương hoặc kiểm tra lại theo identity mới.
- `can-i-deploy` cần dữ liệu environment hiện hành để chọn counterpart versions đúng.
- Sau khi deploy thành công mới ghi nhận deployment, để lần kiểm tra kế tiếp có bối cảnh chính xác.

Không có bước nào dựa trên `"latest"` như định danh ứng dụng.

## 33. Các tình huống cần đặc biệt chú ý

### 33.1. Hotfix xuất phát từ một nhánh release cũ

`order-service` tạo hotfix từ `release/3.7` trong khi `main` đã có bản `3.8`.

Nếu provider CI chỉ lấy latest consumer main, nó có thể bỏ sót Pact của client đang chạy với nhánh release/hotfix. Phải chọn Pact **theo environment/version cần hỗ trợ**, thêm Pact mới từ main khi muốn kiểm tra tương lai.

Version hotfix phải có identity khác version `3.7.0` cũ, dù nó được sinh từ cùng nhánh.

### 33.2. Consumer là mobile app ngoài tầm kiểm soát triển khai

Người dùng mobile có thể vẫn dùng nhiều versions trong nhiều tuần. “Latest version” trên store hoặc main **không đại diện** toàn bộ clients đang sử dụng.

Tổ chức cần một cách liệt kê **các versions còn được hỗ trợ** (có thể dùng release tracking, dữ liệu vận hành và chính sách sản phẩm), từ đó chọn Pact tương ứng. Chỉ đọc latest trên main sẽ bỏ lọt khách hàng dùng binary cũ.

### 33.3. Hai môi trường dùng cùng tên version

`order-service 3.8.0` ở staging và production chỉ đáng tin nếu **cùng artifact identity**. Nếu staging và production được build riêng dưới cùng tên nhưng bytes khác nhau, version ID không còn đại diện chính xác cho một artifact. Nên promote cùng image digest hoặc gắn identity riêng và có bằng chứng tương ứng.

### 33.4. Retry publish sau lỗi mạng

Một job publish Pact cho commit `c101` nhưng timeout. Retry gửi lại **cùng Pact content** với **cùng version c101** có thể là hành vi hợp lý theo tính idempotent của quy trình (phải xác minh với API/Broker version). Không tạo version c102 chỉ vì retry nếu code/artifact thực không đổi.

### 33.5. Force-push hoặc thay đổi Git tag

Nếu branch bị force-push, `main` có thể chỉ tới commit khác. Chính vì thế branch không nên là version ID. Nếu release tag bị chuyển sang commit khác, quy ước SemVer bất biến đã bị vi phạm; cần xác định lại artifact/provenance trước khi dùng verification đã công bố.

## 34. Bài tập 1: chọn Pact đúng cho production

Giả sử có ba phiên bản consumer:

| Consumer | Branch | Trạng thái |
|---|---|---|
| checkout c101 | main | Deployed production |
| checkout c102 | main | Deployed staging |
| checkout f777 | feature/new-price | Pact publish, chưa deploy |

Provider `order p302`:

- PASS với `c102`.
- PASS với `f777`.
- MISSING với `c101`.

**Câu 1.** Có thể deploy p302 vào production dựa trên hai PASS đó không?

**Đáp án:** Chưa đủ bằng chứng. `c101` đang chạy production và chưa có verification phù hợp.

**Câu 2.** Một selector “latest main” chọn c102 có giúp chốt production không?

**Đáp án:** Không. Nó giúp kiểm tra hướng phát triển main, nhưng c101 vẫn là phiên bản production.

**Câu 3.** Nếu c101 đã ngừng được hỗ trợ và thực tế không còn chạy ở đâu?

**Đáp án:** Cần cập nhật dữ liệu deployment/release tracking theo thực tế, xác định các counterparts hiện hành rồi kiểm tra lại candidate trong đúng môi trường. Không xóa nhu cầu c101 chỉ bằng cách bỏ selector.

**Câu 4.** Khi kiểm tra staging, có thể dùng c102 không?

**Đáp án:** Có thể, nếu c102 thực sự là version ở staging và các quan hệ khác cũng đủ bằng chứng. Cần tránh suy từ một PASS đơn lẻ sang toàn bộ đồ thị tích hợp.

## 35. Bài tập 2: phát hiện version collision

Hai job provider:

```text
Job A:
  commit = p301
  image digest = sha256:aaa...
  pact.provider.version = 3.8.0

Job B:
  commit = p302
  image digest = sha256:bbb...
  pact.provider.version = 3.8.0
```

**Câu 1.** Đây có phải hai bản build giống nhau không?

**Đáp án:** Không có cơ sở xem chúng giống nhau; commit và image digest đều khác.

**Câu 2.** Lỗi chính là gì?

**Đáp án:** Hai artifact khác nhau cùng dùng version ID `3.8.0` của cùng pacticipant, làm mất tính duy nhất của định danh.

**Câu 3.** Nếu Job A PASS, có thể áp dụng PASS đó cho Job B không?

**Đáp án:** Không. Cần verification của artifact B với identity riêng.

**Câu 4.** Chỉ đổi branch metadata của Job B có đủ sửa không?

**Đáp án:** Không. Branch không biến một version ID tái sử dụng thành hai identities bất biến.

**Câu 5.** Sửa thế nào?

**Đáp án:** Đặt version khác cho artifact B (chẳng hạn release mới hoặc commit/build identity), verify lại, publish kết quả đúng version và dùng version đó cho can-i-deploy/deployment record.

## 36. Bài tập 3: đọc ma trận có dữ liệu thiếu

Matrix giả định:

| Consumer còn được hỗ trợ | order p301 | order p302 |
|---|---|---|
| checkout c101 (production) | PASS | MISSING |
| mobile m201 (production) | PASS | PASS |
| mobile m202 (latest main) | FAIL | PASS |

**Câu 1.** Provider p302 có thể triển khai chỉ vì PASS với cả mobile m201 và m202 không?

**Đáp án:** Chưa. Cặp checkout c101 ↔ order p302 vẫn MISSING.

**Câu 2.** FAIL giữa mobile m202 và order p301 có nhất thiết cấm rollback production về p301 không?

**Đáp án:** Không tự động. Cần xem mobile m202 có đang hoạt động trong môi trường mục tiêu không, và các versions khác còn được hỗ trợ. Nếu m202 chưa deploy, FAIL đó chưa cùng ý nghĩa với lỗi của mobile production.

**Câu 3.** Một verification PASS cũ của p301 có chứng minh p302 an toàn không?

**Đáp án:** Không. Đó là hai provider versions khác nhau.

**Câu 4.** Nếu p302 đã verify checkout c101 local nhưng Matrix vẫn MISSING?

**Đáp án:** Kiểm tra provider version khi publish results, Pact content/version được chọn, Broker connection và liệu verification thực sự được publish thành công không.

## 37. Câu hỏi tự kiểm tra

1. **`latest` trong Pact selector có phải một commit SHA không?** Không. Đó là một quy tắc chọn phiên bản theo điều kiện, kết quả có thể đổi theo thời gian.
2. **Latest main có chắc là consumer production hiện tại?** Không. Production có thể đang chạy version cũ hơn.
3. **Có thể dùng cùng Pact content cho hai consumer versions khác nhau?** Có, nếu hai ứng dụng versions thật sự có cùng hợp đồng.
4. **Có nên dùng cùng một version ID cho hai provider artifacts khác nhau?** Không, vì phá vỡ provenance của verification và deployment.
5. **Hai pacticipants khác nhau có cùng chuỗi Git SHA version được không?** Có thể; pacticipant name phân biệt các namespace, miễn mỗi version tương ứng artifact/build xác định.
6. **`can-i-deploy` tự chạy Pact tests không?** Không. Nó đánh giá dữ liệu đã được Broker ghi nhận.
7. **`record-deployment` nên chạy trước hay sau deployment thành công?** Sau khi deployment thành công.
8. **Một provider job xanh vì pending failure có chứng minh khả năng deploy không?** Không. Pending failure vẫn cần được hiểu là chưa tương thích đối với cặp tương ứng.
9. **Tại sao image digest quan trọng khi dùng Git SHA?** Vì digest giúp xác định artifact thực được build/deploy; cùng commit có thể bị rebuild khác nhau nếu quy trình không bất biến.
10. **Vì sao không tự sinh UUID mới ở mọi bước pipeline?** Vì build, verification và deployment sẽ mất một identity chung để đối chiếu.

## 38. Checklist phòng tránh rủi ro `latest` và version trùng

- [ ] Mỗi pacticipant có quy ước version **ổn định, không mơ hồ, không tái sử dụng cho build khác**.
- [ ] Không sử dụng `latest`, `main`, `SNAPSHOT` hoặc `production` làm **application version identity** cho nhiều builds.
- [ ] Version ánh xạ được đến commit, CI run và artifact/digest.
- [ ] Nếu dùng SemVer, release tag/artifact được quản lý bất biến.
- [ ] Nếu dùng commit SHA, quy trình build đảm bảo truy vết hoặc bổ sung build ID/digest khi cần.
- [ ] Consumer Pact được publish với version và branch thuộc **đúng build đã chạy tests**.
- [ ] Provider verification dùng **đúng provider version** của artifact đã test.
- [ ] Provider pipeline lưu Pact selectors và các Pact versions/contents được chọn khi dùng latest.
- [ ] Latest theo branch chỉ dùng khi phù hợp mục tiêu phát triển; không tự thay thế tập consumer deployed.
- [ ] Nhánh và environment không bị dùng thay nhau; deployment/release records phản ánh thực tế.
- [ ] `can-i-deploy` sử dụng version candidate cụ thể và environment đích đúng.
- [ ] PASS, FAIL và MISSING trong Matrix được phân biệt, không xem thiếu kết quả là pass.
- [ ] Pending/WIP được hiểu đúng, không được dùng để bỏ qua tương thích của bản đang cần deploy.
- [ ] Một kết quả provider PASS không được áp sang provider version khác.
- [ ] Bằng chứng của Pact content cũ không tự áp sang Pact content mới.
- [ ] Đã xem xét các consumer versions cùng tồn tại trong rolling deployment hoặc còn được hỗ trợ trên mobile.
- [ ] Deploy **chính artifact đã test** hoặc bảo đảm provenance/tính tương đương được xác minh.
- [ ] `record-deployment` được chạy sau khi deploy thành công với đúng version.
- [ ] Có quy trình xử lý khi phát hiện version collision: định danh mới, verify lại, cập nhật deployment theo thực tế.
- [ ] Mọi build/publish/deploy step dùng **cùng identity**, không tự tạo một identity khác ở từng bước.
- [ ] CI cảnh báo version rỗng, nhãn biến thiên, hoặc artifact không khớp verification provenance.
- [ ] Đã kiểm tra đủ các cạnh consumer → provider có liên quan, kể cả message Pact, không chỉ “latest của một consumer”.

**Ghi nhớ:** **`latest` là một lựa chọn dữ liệu có thể thay đổi; version phải là danh tính của một build/artifact có thể truy vết.** Việc kiểm thử hợp đồng chỉ tạo ra bằng chứng đáng tin khi Pact của consumer, verification của provider và deployment đều được gắn với **đúng những versions thật**. Dùng `latest` thiếu nhánh/môi trường có thể bỏ sót consumer đang vận hành; tái sử dụng version ID có thể làm Matrix mất khả năng diễn giải. Kết hợp version bất biến, branch metadata, Pact Broker, provider verification, `can-i-deploy` và deployment tracking chính xác là nền tảng để CI/CD phát hiện breaking changes mà không đưa ra quyết định từ một bằng chứng bị gắn nhầm.
