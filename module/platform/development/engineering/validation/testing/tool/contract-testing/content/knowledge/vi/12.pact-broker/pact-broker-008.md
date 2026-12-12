# Đọc Pact Matrix và đồ thị phụ thuộc tích hợp

Khi chỉ có một consumer gọi một provider, việc đọc kết quả Pact khá đơn giản: consumer công bố hợp đồng, provider xác minh rồi cả hai phối hợp phát hành. Vấn đề trở nên khó hơn khi **một provider phục vụ nhiều consumer**, mỗi nhóm triển khai phiên bản riêng và các ứng dụng liên tục thay đổi trên những nhánh khác nhau. Một provider verification xanh trên build mới **không tự trả lời** liệu build ấy an toàn với *tất cả consumer đang chạy trên production*. Ngược lại, một lần verification thất bại với Pact cũ không nhất thiết có nghĩa thay đổi hiện tại không thể triển khai, nếu phiên bản consumer ấy đã ngừng được sử dụng.

**Pact Matrix** và **đồ thị phụ thuộc tích hợp** là hai cách đọc dữ liệu do **Pact Broker** quản lý để trả lời những câu hỏi này:

- **Matrix:** Tổ hợp **consumer version + provider version + nội dung hợp đồng + kết quả xác minh** nào đã có bằng chứng tương thích?
- **Đồ thị phụ thuộc:** Service nào đang tiêu thụ hợp đồng của service nào, và thay đổi một thành phần có thể ảnh hưởng những bên nào?
- **Quyết định triển khai:** Đối với **môi trường đích và các phiên bản đang hoặc sẽ cùng tồn tại**, bằng chứng xác minh đã đủ hay còn thiếu?

Bài thuộc chương **Pact Broker** của mô-đun thực hành **contract testing Java/Spring** bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào cách đọc dữ liệu và ra quyết định kỹ thuật, không biến Pact Broker thành một dashboard “xanh/đỏ” không có ngữ cảnh.

> **Kết luận cần nhớ trước:** Một dấu **PASS** chỉ có ý nghĩa với **cặp phiên bản/hợp đồng đã được kiểm chứng**. Một trạng thái **UNKNOWN/MISSING** không phải PASS, và một kết quả **FAIL** của Pact không còn liên quan đến môi trường đích có thể không chặn quyết định deploy đang xét.

## 1. Vì sao cần Pact Matrix?

Giả sử có ba ứng dụng:

- `checkout-web` gọi `order-service` để đọc và tạo đơn hàng.
- `mobile-app` cũng gọi `order-service` nhưng dùng các endpoint/field khác.
- `order-service` có các bản build `3.2.0`, `3.3.0` và `3.4.0`.

Đội provider kiểm tra `order-service 3.3.0` với hợp đồng của `mobile-app` và nhận **PASS**. Có thể kết luận nâng toàn bộ production lên `3.3.0` không?

**Chưa thể.** Nếu `checkout-web` đang chạy phiên bản phụ thuộc một trường `totalAmount` mà `3.3.0` đã loại bỏ, provider verification của riêng mobile không phát hiện vấn đề đó.

Tương tự, nếu `3.4.0` chưa được verify với Pact của checkout, việc API nhìn “có vẻ giống” phiên bản `3.2.0` không đủ để coi là tương thích.

Pact Matrix thu thập **những cặp đã xác minh** và giúp chỉ ra **cặp chưa có kết quả**. Kết hợp với dữ liệu deployment/environment, nhóm trả lời chính xác: *định deploy phiên bản nào, vào đâu, cần tương thích với ai?*

## 2. Các khái niệm nền tảng trước khi đọc Matrix

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Pacticipant** | `checkout-web`, `order-service` | Ứng dụng/khối hệ thống được định danh trong Broker |
| **Consumer** | `checkout-web` | Bên định nghĩa những tương tác nó cần từ provider |
| **Provider** | `order-service` | Bên thực hiện các tương tác theo hợp đồng |
| **Consumer version** | `checkout-web 1.7.0` | Phiên bản có thể truy vết của code/build consumer |
| **Provider version** | `order-service 3.3.0` | Phiên bản code/build provider được kiểm thử |
| **Pact** | Hợp đồng checkout → order | Bộ interaction được consumer công bố |
| **Pact content** | JSON interaction và matching rules | Nội dung hợp đồng; có thể giống nhau giữa nhiều consumer versions |
| **Verification** | `order-service 3.3.0` kiểm tra một Pact cụ thể | Bằng chứng provider đã kiểm tra hợp đồng đó |
| **Branch** | `main`, `feature/new-order` | Nhánh phát triển gắn với phiên bản code |
| **Environment** | `staging`, `production` | Nơi các phiên bản được triển khai/vận hành |
| **Matrix** | Các cặp version và kết quả | Dữ liệu tương thích dựa trên contract verification |
| **can-i-deploy** | Hỏi về một version trước deploy | Quyết định dựa trên các bằng chứng theo môi trường/version mục tiêu |

Tên `pacticipant` thường là **tên định danh ổn định** cho một ứng dụng; không nhất thiết là hostname, Kubernetes Service name hay Maven artifact ID. Một pacticipant có thể vừa là provider cho hệ thống khác vừa là consumer của dịch vụ tiếp theo.

**Không nhầm “Pact version” với “consumer application version”.** Consumer công bố một nội dung Pact gắn với phiên bản ứng dụng của mình. Broker còn có thể nhận diện nội dung hợp đồng bằng danh tính nội dung, vì nhiều phiên bản consumer có thể công bố cùng một hợp đồng không thay đổi.

## 3. Mô hình dữ liệu: Matrix không chỉ là bảng hai cột

Hình dung mỗi bằng chứng tương thích gắn với các thông tin:

```text
consumer:       checkout-web
consumerVersion: 1.7.0
provider:       order-service
providerVersion: 3.2.0
pactContent:    nội dung hợp đồng C-A
verification:   SUCCESS
verifiedAt:     thời điểm chạy provider verification
```

Dữ liệu thực của Pact Broker có những quan hệ và metadata cụ thể theo phiên bản Broker/API; cấu trúc trên là **mô hình khái niệm**, không phải JSON response chính xác của Matrix API.

Cần phân biệt **ba thời điểm**:

1. **Consumer publish Pact:** hợp đồng được gửi lên Broker với consumer version; **chưa có nghĩa provider đã kiểm tra**.
2. **Provider publish verification:** provider version cụ thể đã thử xác minh nội dung Pact, trả kết quả pass/fail.
3. **Ứng dụng được deploy hoặc release:** công cụ triển khai ghi nhận phiên bản đang hoạt động trong environment tương ứng.

Một bản Pact được publish chỉ là *yêu cầu hợp đồng*. Một verification được publish là *bằng chứng về một provider build*. Một deployment record là *ngữ cảnh để chọn tập phiên bản cần tương thích*.

## 4. Hướng của đồ thị phụ thuộc: consumer → provider

Khi `checkout-web` sử dụng API của `order-service`, ta ký hiệu:

```text
checkout-web --> order-service
```

Mũi tên đọc là **“checkout-web phụ thuộc vào order-service”**, không phải “checkout-web triển khai order-service” hay “order-service phụ thuộc checkout-web”.

Đồ thị ví dụ:

```mermaid
flowchart LR
    C["checkout-web<br/>consumer"]
    M["mobile-app<br/>consumer"]
    O["order-service<br/>provider và consumer"]
    P["payment-service<br/>provider"]
    N["notification-service<br/>consumer thông điệp"]
    C -->|HTTP Pact| O
    M -->|HTTP Pact| O
    O -->|HTTP Pact| P
    N -->|Message Pact| P
```

Những cạnh này trả lời các câu hỏi:

- `order-service` thay đổi API → kiểm tra consumer trực tiếp `checkout-web` và `mobile-app`.
- `payment-service` thay đổi HTTP API phục vụ order → kiểm tra `order-service` ở vai trò consumer.
- `payment-service` thay đổi event format → kiểm tra `notification-service` ở vai trò consumer thông điệp.
- `checkout-web` không có Pact edge trực tiếp đến `payment-service` trong ví dụ này; không thể tự suy kết quả tương thích của cạnh checkout → order từ một verification của cạnh order → payment.

**Đồ thị nói “ai phụ thuộc vào ai”; Matrix nói “những phiên bản nào trên mỗi cạnh đã được chứng minh tương thích”.** Hai lớp thông tin phải được đọc cùng nhau.

## 5. Một Matrix minh họa: sáu cặp phiên bản

Xét **hai consumer versions đang hoạt động** và **ba provider versions**:

- `checkout-web 1.7.0` phát hành Pact nội dung `C-A`.
- `mobile-app 2.5.0` phát hành Pact nội dung `C-B`.
- `order-service` có ba build `3.2.0`, `3.3.0`, `3.4.0`.

Ma trận kết quả giả định:

| Consumer version / Pact | order 3.2.0 | order 3.3.0 | order 3.4.0 |
|---|---|---|---|
| checkout-web 1.7.0 / C-A | **PASS** | **FAIL** | **MISSING** |
| mobile-app 2.5.0 / C-B | **PASS** | **PASS** | **PASS** |

Tất cả dữ liệu trên là **tình huống giả lập để học cách đọc**, không phải kết quả của một Broker cụ thể.

Chú giải:

- **PASS:** Có verification thành công thích hợp cho nội dung Pact và provider version đang xét.
- **FAIL:** Có verification thất bại liên quan đến tổ hợp đó.
- **MISSING/UNKNOWN:** Chưa có bằng chứng verification đủ để kết luận tương thích cho tổ hợp đó.
- Một Matrix UI/API thực có thể dùng tên trạng thái và cách hiển thị khác; hãy đọc nội dung và bộ lọc của truy vấn thay vì dựa vào màu sắc.

### Đọc theo hàng: một consumer cần những provider nào?

Dòng `checkout-web 1.7.0`:

- `order-service 3.2.0` đã được chứng minh tương thích.
- `order-service 3.3.0` có kết quả không tương thích.
- `order-service 3.4.0` thiếu bằng chứng.

Đó là lịch sử tương thích **của consumer version này** với các provider versions đã được xem xét.

### Đọc theo cột: một provider phục vụ được consumer nào?

Cột `order-service 3.3.0`:

- PASS với `mobile-app 2.5.0`.
- FAIL với `checkout-web 1.7.0`.

Vì vậy, **nếu cả hai consumer đang hoạt động và cần được hỗ trợ**, không nên kết luận `order-service 3.3.0` đã sẵn sàng triển khai chỉ dựa trên kết quả xanh của mobile.

### Đọc ô trống

`order-service 3.4.0` pass với mobile nhưng còn **MISSING** với checkout. Không có dữ liệu **không phải** là dữ liệu phủ định; nhưng khi quyết định deploy dựa trên hợp đồng, nó cũng **không thể được xem là PASS**.

Cần chạy provider verification tương ứng, bảo đảm đúng Pact/consumer version được chọn và publish kết quả với provider version `3.4.0`.

## 6. Từ Matrix đến quyết định triển khai: cần ngữ cảnh môi trường

Giả sử production hiện có:

| Pacticipant | Version đã triển khai | Vai trò |
|---|---|---|
| checkout-web | `1.7.0` | Consumer của order |
| mobile-app | `2.5.0` | Consumer của order |
| order-service | `3.2.0` | Provider |

Bây giờ đội order cân nhắc thay `order-service 3.2.0` bằng `3.3.0`.

Matrix đã cho biết `3.3.0` **FAIL** với checkout `1.7.0`. Nếu checkout ấy vẫn chạy trên production và tiếp tục gọi API đã thay đổi, có một phụ thuộc trực tiếp chưa tương thích. **Không nên deploy provider build ấy theo chính sách yêu cầu các contract đều được verify thành công**, trừ khi có kế hoạch phiên bản/triển khai khác đã được kiểm tra đầy đủ.

Nếu muốn deploy `3.4.0`, tình hình khác: có PASS với mobile nhưng **thiếu kết quả** với checkout. Việc cần làm là **bổ sung verification**, không suy đoán rằng `3.4.0` đã sửa lỗi của `3.3.0`.

Chỉ có thể kết luận về một version **khi biết đúng tập consumer/provider versions cần cùng tồn tại trong môi trường đích**. Đó là lý do các lệnh truy vấn can-i-deploy thường cần thông tin environment.

## 7. Matrix là bằng chứng về hợp đồng, không phải sơ đồ runtime đầy đủ

Pact Matrix tập trung vào những mối quan hệ **đã được công bố và xác minh qua Pact**. Nó không tự nhận diện mọi phụ thuộc runtime trong hệ thống.

Ví dụ:

- Một service gọi trực tiếp database của service khác mà không có Pact.
- Một consumer đọc sự kiện qua Kafka nhưng chưa có message Pact.
- Một hệ thống truy cập Redis, SMTP hoặc storage bên ngoài.
- Một gateway thêm path prefix, JWT validation hoặc rate limiting.
- Một client phiên bản cũ đang chạy ngoài quản lý deployment tracking của Broker.

Những quan hệ đó có thể **không xuất hiện trên đồ thị Pact**, dù thực tế vẫn tồn tại.

Vì vậy, đồ thị Pact nên được hiểu là **đồ thị quan hệ hợp đồng đã được quản lý**, không phải inventory tuyệt đối của tất cả network calls, IAM relationships và infrastructure dependencies.

Nếu một ứng dụng phụ thuộc hệ thống bên ngoài nhưng chưa có Pact, “không thấy cạnh” không đồng nghĩa “không có rủi ro”.

## 8. Phiên bản code và nội dung Pact có thể thay đổi độc lập

Giả sử `checkout-web` có:

```text
checkout 1.7.0 -> Pact content C-A
checkout 1.7.1 -> Pact content C-A (không đổi)
checkout 1.8.0 -> Pact content C-C (thêm trường mới)
```

Version `1.7.1` khác `1.7.0` ở mã ứng dụng nhưng **không làm thay đổi hợp đồng**. Broker có thể dùng quan hệ danh tính nội dung Pact để diễn giải/correlate các verification của hợp đồng giống hệt nhau theo khả năng và mô hình của Broker version đang dùng.

Tuy nhiên:

- Không coi **mọi build mới** mặc nhiên dùng hợp đồng cũ nếu chưa publish Pact tương ứng.
- Không dùng kết quả verification của **nội dung C-A** để chứng minh **C-C** tương thích nếu nội dung thực đã đổi.
- Không suy từ tên phiên bản `1.8.0` rằng hợp đồng chắc chắn breaking. Điều quan trọng là **các interaction/matching rules thực sự thay đổi thế nào**.
- Không coi việc tăng số bản vá/nhỏ/lớn của SemVer là bằng chứng thay cho provider verification.

**Pact content** và **app version** là hai khái niệm cần nhìn đồng thời: nội dung cho biết các kỳ vọng nào được kiểm tra, phiên bản cho biết những build nào sẽ sống cùng nhau.

## 9. Một provider version có thể đã verify nhiều hợp đồng

`order-service 3.4.0` không có “một kết quả Pact toàn cục” duy nhất. Nó có thể được đối chiếu với nhiều Pact từ các consumer:

```text
order-service 3.4.0
  ├─ Pact checkout-web C-A    -> MISSING
  ├─ Pact mobile-app C-B      -> PASS
  ├─ Pact admin-dashboard C-D -> PASS
  └─ Pact partner-api C-E     -> FAIL
```

Vì vậy:

- **“Provider verification pass”** trong log của một job có thể chỉ nói về **những Pact mà job đó đã chọn**.
- Nếu selector của provider pipeline chỉ lấy Pact từ `mobile-app`, kết quả xanh không xác minh checkout.
- Nếu một consumer đã được retire, có thể không cần chặn phát hành vì Pact của nó trong một môi trường nhất định, nhưng phải xác nhận retire/version/deployment chính xác chứ không đơn thuần bỏ qua kết quả đỏ.
- Một provider có nhiều interaction trong mỗi Pact; báo cáo nên cho thấy **những interaction nào đã thực thi**, không chỉ một ô gộp trong bảng.

**Kết quả tổng hợp chỉ đáng tin khi hiểu rõ phạm vi truy vấn, nguồn Pact và tập version được chọn.**

## 10. “Latest” không đồng nghĩa “đang chạy trên production”

Đây là một trong những sai lầm nguy hiểm nhất khi đọc Broker.

Giả sử:

```text
checkout-web:
  v1.7.0  deployed production
  v1.8.0  latest trên main
  v1.9.0-dev đang phát triển ở nhánh feature
```

`v1.8.0` là phiên bản gần nhất trên `main` nhưng **không nhất thiết đã triển khai**. `v1.9.0-dev` có thể mới hơn về thời gian nhưng chỉ là một nhánh thử nghiệm. `v1.7.0` mới là phiên bản phải xem xét khi quyết định provider build nào tương thích với checkout đang chạy trên production.

Tương tự, những thứ sau **không đồng nhất**:

- Latest published Pact.
- Latest consumer version trên một branch.
- Latest provider build đã verify.
- Latest provider version được deploy ở production.
- Latest verification run.
- Version đang được cân nhắc release.

Cần **chọn đúng version selector và environment** theo câu hỏi. Xem “latest Pact” rồi kết luận về production là một lỗi chọn dữ liệu, không phải lỗi của Pact matching rules.

## 11. Dữ liệu branch, environment và deployment có vai trò khác nhau

| Metadata | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| **Branch** | `main` | Code/Pact đến từ luồng phát triển nào? |
| **Consumer version** | `checkout 1.7.0` | Build nào đã tạo/publish Pact? |
| **Provider version** | `order 3.3.0` | Build nào đã verify Pact? |
| **Environment** | `production` | Tập phiên bản nào đang hoạt động hoặc cần tương thích ở đây? |
| **Deployment record** | `checkout 1.7.0` deployed to production | Ai đang chạy trong môi trường đó? |
| **Verification result** | PASS/FAIL | Kết quả xác minh nội dung Pact với provider build là gì? |

Branch **không thể thay thế environment**. Một service deploy vào production từ nhánh `main`, nhưng nhiều phiên bản khác nhau từ `main` vẫn có thể đang được vận hành.

Tag hoặc tên release có thể được dùng tùy quy trình và phiên bản Broker, nhưng với các workflow hiện đại nên phân biệt rõ **record-deployment**, **record-release** và branch/version metadata theo cách công cụ hỗ trợ. Không suy rằng gắn tag `production` luôn tương đương việc đã khai báo version deployed trong môi trường production.

## 12. Đặt câu hỏi đúng cho `can-i-deploy`

`can-i-deploy` là công cụ truy vấn bằng chứng của Pact Broker để hỗ trợ quyết định triển khai một phiên bản ứng dụng. Nó không chỉ hỏi “có verification PASS nào không?” mà cần xét **những ứng dụng/phiên bản liên quan trong môi trường mục tiêu** theo cách Broker được cấu hình và cập nhật.

Ví dụ dòng lệnh **minh họa** (cú pháp thực cần phù hợp với phiên bản Pact Broker CLI trong dự án):

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version 3.3.0 \
  --to-environment production
```

Ý nghĩa:

- `--pacticipant order-service`: version của ứng dụng muốn triển khai.
- `--version 3.3.0`: đúng provider build đang cân nhắc.
- `--to-environment production`: kiểm tra với bối cảnh các version được quản lý ở production.

Trước khi chạy, CI cần cấu hình **Broker base URL và credential** bằng secret/config thích hợp, không hardcode token trong code hay command được commit.

### Ba loại kết quả cần phân biệt

**Có thể deploy:** Broker có bằng chứng tương thích cần thiết theo tập version/quan hệ đang xét. Điều này **không bảo đảm** mọi security/performance/operational test đều pass.

**Không thể deploy do verification failure:** Có ít nhất một quan hệ quan trọng không đạt yêu cầu tương thích theo dữ liệu đã có. Cần xem cạnh/consumer/version nào fail.

**Chưa thể kết luận do thiếu verification:** Broker không có đủ bằng chứng cho những cặp cần thiết. Cần chạy hoặc publish provider verification đúng cặp, không suy đoán PASS.

Các công cụ/phiên bản có thể hiển thị thông điệp/exit code khác nhau. Khi đọc kết quả, phân tích **nguyên nhân của từng quan hệ** thay vì gộp fail và missing làm một.

## 13. Matrix không tự chạy test khi bạn mở trang hoặc gọi can-i-deploy

Một ngộ nhận phổ biến:

> “Nếu tôi gọi can-i-deploy, Broker sẽ chạy lại consumer test và provider test.”

Không. Broker chủ yếu **lưu và truy vấn bằng chứng đã công bố**. Lệnh `can-i-deploy` trả kết quả dựa trên dữ liệu Pact, version, verification và môi trường mà Broker đã có.

Nếu Pact mới được publish nhưng provider chưa chạy verification, Matrix sẽ không tự sinh một PASS. Cần provider CI:

1. Lấy Pact liên quan.
2. Khởi chạy đúng provider build và test target.
3. Chuẩn bị `@State` cho từng interaction.
4. Gửi HTTP request đến provider thật hoặc xác minh message producer theo cơ chế thích hợp.
5. Publish verification kết quả với **provider version đúng**.
6. Để Broker cập nhật dữ liệu mà `can-i-deploy` dùng.

Webhooks có thể **kích hoạt pipeline** khi có Pact mới hoặc provider build mới, nhưng webhook không thay thế việc test thực sự chạy và publish bằng chứng.

## 14. Trạng thái pending: đừng đọc “build xanh” thành “contract đã tương thích”

Một số workflow Pact Broker hỗ trợ **pending pacts**. Cơ chế này giúp nhóm provider tiếp nhận Pact mới của consumer mà không nhất thiết làm build provider đỏ ngay khi **consumer thêm kỳ vọng mới mà provider chưa hỗ trợ**.

Nhưng phải đọc đúng:

- Một verification **thất bại** vẫn là thất bại về tương thích cho Pact/provider version được kiểm tra.
- Khi được đánh dấu **pending** theo cơ chế hỗ trợ, thất bại đó có thể **không làm fail build provider**.
- **Pending không chuyển kết quả thất bại thành PASS.**
- `can-i-deploy` vẫn cần bằng chứng tương thích thích hợp trước khi cho phép một tổ hợp phiên bản triển khai cùng nhau.

Ví dụ:

```text
checkout-web 1.8.0 publishes a new Pact C-C
order-service 3.3.0 verifies C-C -> FAIL
verification is pending for provider workflow -> provider CI may remain green
matrix compatibility for this pair -> not proven compatible
```

Nếu đọc mỗi badge “CI green” mà bỏ trạng thái pending và kết quả verification chi tiết, đội triển khai có thể hiểu sai.

### WIP pacts không phải pending pacts

**WIP pacts (work in progress)** là một cơ chế chọn thêm các Pact mới phù hợp để provider sớm phát hiện kỳ vọng từ consumer, tùy cài đặt version selectors/branch. **Pending** là cơ chế xử lý ảnh hưởng của một verification failure đến build. Chúng hỗ trợ quá trình phối hợp nhưng không phải cùng một điều kiện.

Không nên dùng WIP/Pending như cách **né** contract verification. Mục tiêu là nhìn thấy yêu cầu mới sớm, trong khi vẫn bảo vệ các phiên bản đang cần tương thích.

## 15. Đọc đồ thị phụ thuộc với nhiều tầng

Xét:

```mermaid
flowchart LR
    WEB["checkout-web"]
    ORD["order-service"]
    PAY["payment-service"]
    LED["ledger-service"]
    NOT["notification-service"]
    WEB -->|HTTP| ORD
    ORD -->|HTTP| PAY
    PAY -->|HTTP| LED
    NOT -->|Message| PAY
```

Cạnh `WEB → ORD` và `ORD → PAY` cho thấy một đường phụ thuộc gián tiếp từ checkout đến payment.

Khi `payment-service` phát hành bản mới:

1. Kiểm tra **trực tiếp** Pact trên cạnh `order-service → payment-service`.
2. Nếu payment thay event mà notification dùng, kiểm tra **trực tiếp** Pact `notification-service → payment-service`.
3. Nếu order-service phải thay code để thích nghi với payment, cần kiểm tra lại contract `checkout-web → order-service` **với phiên bản order-service mới**.
4. Kiểm tra triển khai của các thành phần liên quan theo thứ tự và môi trường cụ thể.

**Không được suy ra:** Nếu `ORD → PAY` PASS và `WEB → ORD` PASS ở **những cặp version không nhất quán**, thì toàn bộ luồng đã an toàn. Cần bảo đảm **các versions thực sự cùng triển khai** và mỗi cạnh bắt buộc có bằng chứng phù hợp.

### Đồ thị phụ thuộc là công cụ phân tích tác động

Một thay đổi ở provider có thể lan tới các consumer trực tiếp và, thông qua việc consumer đó thay code để thích nghi, lan tới các upstream consumers. Nhưng Pact Matrix chỉ chứng minh **những cạnh hợp đồng đã được verify**, không tự mô phỏng giao dịch nghiệp vụ xuyên nhiều service.

## 16. Vì sao không nhân kết quả PASS qua các cạnh?

Giả sử:

```text
checkout v1.7.0 -> order v3.2.0       PASS
order v3.3.0    -> payment v5.1.0    PASS
```

Hai kết quả trên **không** chứng minh:

```text
checkout v1.7.0 -> order v3.3.0       PASS
```

Vì `order v3.3.0` có thể thay đổi response HTTP cho checkout trong khi vẫn gọi payment đúng hợp đồng.

Đây là lỗi suy luận “PASS có tính bắc cầu”. **Contract verification không có tính bắc cầu tự động** giữa những cạnh hoặc provider versions khác nhau.

Khi đánh giá cả chuỗi, dựng một bảng:

| Cạnh | Cặp version cần chạy chung | Bằng chứng |
|---|---|---|
| checkout → order | checkout 1.7.0 + order 3.3.0 | FAIL |
| order → payment | order 3.3.0 + payment 5.1.0 | PASS |
| notification → payment | notification 2.0.0 + payment 5.1.0 | PASS |

Hệ thống vẫn có rủi ro ở cạnh checkout → order. Không thể bù bằng hai kết quả PASS khác.

## 17. Cách đọc một thay đổi phá vỡ tích hợp

Giả sử provider `order-service 3.3.0` đổi:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

thành:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "amount": 125000
}
```

`mobile-app` có thể không dùng `totalAmount` và vẫn PASS. `checkout-web 1.7.0` cần trường đó để hiển thị hóa đơn và FAIL.

Đọc theo thứ tự:

1. **Xác định cạnh:** checkout-web → order-service.
2. **Xác định versions:** consumer 1.7.0 và provider 3.3.0.
3. **Xác định nội dung Pact:** field `totalAmount` có xuất hiện trong expectation/matcher không?
4. **Xác định kết quả verification:** mismatch vì thiếu field hay sai kiểu/status?
5. **Xác định tình trạng triển khai:** checkout 1.7.0 có đang chạy trong môi trường đích không?
6. **Quyết định xử lý:** provider giữ tương thích ngược, hoặc consumer chuyển phiên bản có thể xử lý format mới và xác minh các cặp cần thiết trước khi gỡ field cũ.

Không nên sửa Pact của checkout 1.7.0 để bỏ `totalAmount` nếu **binary consumer 1.7.0 vẫn đang dùng field đó**. Pact thuộc phiên bản đã công bố phản ánh nhu cầu của phiên bản ấy.

## 18. Quy trình phát triển tương thích ngược dựa trên Matrix

Một cách nâng provider khi muốn đổi API:

**Giai đoạn A — Expand:** Provider hỗ trợ song song field/behavior cũ và mới; verify với consumer versions đang chạy.

**Giai đoạn B — Consumer migration:** Consumer version mới chuyển sang interface mới, publish Pact mới, và provider verify nội dung Pact mới.

**Giai đoạn C — Deploy consumer:** Ghi nhận những phiên bản mới đã thực sự được triển khai. Không chỉ đánh dấu “đã merge main”.

**Giai đoạn D — Contract:** Chỉ khi các consumer cần field cũ đã rời môi trường liên quan, mới cân nhắc bỏ hỗ trợ cũ và verify lại các cặp đang cần.

Dữ liệu Matrix và deployment tracking giúp trả lời câu hỏi **“còn ai phụ thuộc vào hợp đồng cũ?”**. Nó không tự đưa ra chính sách deprecation; các đội cần quyết định lịch triển khai và khả năng rollback.

### Bảng tình huống

| Mốc | checkout 1.7.0 cần totalAmount | checkout 1.8.0 dùng amount | order provider | Kết luận |
|---|---|---|---|---|
| Ban đầu | Production | Chưa deploy | 3.2.0 hỗ trợ cũ | Có thể đang tương thích |
| Expand | Production | Chưa deploy | 3.3.1 hỗ trợ cả hai | Có cơ hội verify cả hai |
| Migrate | Đang thay dần | Production một phần | 3.3.1 hỗ trợ cả hai | Chưa được gỡ field cũ nếu vẫn có consumer cũ |
| Contract | Không còn ở môi trường đích | Production | 3.4.0 bỏ field cũ | Chỉ quyết định khi bằng chứng đúng version đã đầy đủ |

Với mobile app hoặc desktop app phân phối ngoài quản lý của doanh nghiệp, “đã deploy bản mới” không đồng nghĩa mọi người dùng đã nâng cấp. Pact deployment tracking chỉ chính xác nếu nó đại diện được **tập client versions thực sự cần hỗ trợ**.

## 19. Cách một Matrix được điền bằng chứng từ CI

### Pipeline consumer

```text
checkout-web commit/build 1.8.0
        |
        v
JUnit 5 Pact consumer tests
        |
        v
Pact file(s) được sinh
        |
        v
Publish Pact với consumer version 1.8.0 và branch phù hợp
        |
        v
Pact Broker ghi nhận Pact content của checkout 1.8.0
```

Consumer Pact test cần gọi HTTP client thật với Pact MockServer (hoặc message handler thực đối với message Pact), không chỉ mock toàn bộ client/handler.

Đây mới là bước **công bố phụ thuộc của consumer**. Matrix chưa thể kết luận provider phiên bản mới tương thích nếu chưa có verification phù hợp.

### Pipeline provider

```text
order-service commit/build 3.4.0
        |
        v
Provider verifier lấy Pact qua selectors/Broker
        |
        v
@State chuẩn bị dữ liệu
        |
        v
Pact provider verification gọi ứng dụng thật
        |
        v
PASS/FAIL theo matching rules
        |
        v
Publish verification với provider version 3.4.0
        |
        v
Matrix cập nhật bằng chứng cho các Pact đã verify
```

Với HTTP, verifier có thể dùng `HttpTestTarget`/`HttpsTestTarget` hoặc `MockMvcTestTarget` tùy ranh giới kiểm thử. Với messaging, có thể gọi hàm tạo message production qua cơ chế message provider verification. **Phạm vi target phải đúng với bằng chứng mà pipeline tuyên bố.**

## 20. Ví dụ cấu hình kết quả verification trong Pact JVM

Dự án Java/Spring sử dụng Pact JVM thường cấu hình những thông tin như:

```text
Pact Broker URL                 -> địa chỉ Broker
Broker token                    -> secret của pipeline
Provider pacticipant            -> order-service
Provider application version    -> 3.4.0
Publish verification results    -> enabled trong provider CI
Pact selectors                  -> consumer Pact nào cần kiểm tra
Provider branch                 -> main hoặc nhánh thực tế
```

Các property Pact JVM thường gặp (cần đối chiếu với version plugin đang dùng):

```properties
pact.provider.version=3.4.0
pact.verifier.publishResults=true
```

Hai dòng trên minh họa cách thông tin phiên bản/publish verification có thể được chuyển cho Pact JVM. Trong môi trường thực, hãy dùng build/commit version có thể truy vết và secret của CI. Không đánh đồng `3.4.0` do người viết test nhập thủ công với build thực vừa chạy.

**Lỗi nguy hiểm:** Provider test thực thi từ code mới nhưng publish verification dưới version cũ `3.2.0`. Broker có thể lưu kết quả trên một cặp phiên bản **không đúng build**. Đọc Matrix lúc đó dẫn tới quyết định sai dù test logic chạy bình thường.

## 21. Chọn Pact ở provider pipeline: selectors quan trọng

Một provider build có thể phải xác minh:

- Pact của các consumer đang **deployed/released** trong môi trường cần bảo vệ.
- Pact từ consumer branch `main` để phát hiện thay đổi sắp đến.
- Pact WIP/new được chọn theo cơ chế hỗ trợ để hợp tác sớm.
- Pact của một consumer phiên bản cụ thể trong quá trình release phối hợp.

Nếu selector quá hẹp, provider pipeline có thể báo PASS chỉ vì **không nhận được** Pact quan trọng. Nếu selector quá rộng mà không hiểu pending/branch, pipeline có thể bị chặn bởi những thử nghiệm không liên quan đến môi trường đích.

Do đó cần kiểm tra:

1. Selector đang chọn những consumer Pact versions nào?
2. Những Pact nào thực sự được tải xuống?
3. Có bao nhiêu interaction được verifier chạy?
4. Kết quả pass/fail thuộc những nội dung Pact nào?
5. Có pending/WIP status hay không?
6. Kết quả được publish với đúng provider version và branch không?

**Một pipeline chạy được không đồng nghĩa Matrix đã đầy đủ cho môi trường bạn chuẩn bị deploy.**

## 22. Ghi nhận deployment sau khi phát hành thành công

Giả sử `order-service 3.4.0` đã được kiểm tra và triển khai vào `production`. Pipeline có thể ghi nhận deployment qua công cụ Pact Broker CLI:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version 3.4.0 \
  --environment production
```

Đây là lệnh mẫu về luồng, không phải lệnh đang được chạy. Cấu hình Broker URL/token và cú pháp tham số có thể khác theo phiên bản CLI.

**Thứ tự quan trọng:**

1. Build và test version xác định.
2. Gọi `can-i-deploy` cho version vào environment đích.
3. Thực hiện deployment bằng công cụ release thực tế.
4. **Chỉ sau khi deployment thành công**, ghi nhận version đã deploy.

Nếu gọi `record-deployment` trước khi release thật sự thành công, Broker có thể hiểu nhầm về tập versions đang vận hành và đưa ra câu trả lời sai cho các lần `can-i-deploy` tiếp theo.

Với hệ thống phân phối dạng thư viện, desktop/mobile hoặc artifact **release** không tương đương server deployment, cần cân nhắc cơ chế ghi nhận release/supported versions phù hợp, thay vì đánh dấu triển khai một mobile binary như một server production duy nhất.

## 23. Nhìn Matrix từ hai chiều quyết định

**Provider muốn deploy:** Hỏi provider candidate có tương thích với các **consumer versions đang hoạt động ở môi trường đích** không?

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version 3.4.0 \
  --to-environment production
```

**Consumer muốn deploy:** Hỏi consumer candidate có tương thích với các **provider versions ở môi trường đích** không?

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-web \
  --version 1.8.0 \
  --to-environment production
```

Ở cả hai chiều, công cụ vẫn dựa trên verification phù hợp của các hợp đồng liên quan, nhưng **tập versions được lựa chọn khác**.

Nếu `checkout-web 1.8.0` yêu cầu endpoint mới, nhưng `order-service 3.2.0` đang chạy production chưa có endpoint ấy, consumer candidate cần chờ provider hỗ trợ trước, hoặc phát hành theo trình tự backward-compatible đã được kiểm chứng.

Vì vậy “provider build pass” và “consumer build pass” vẫn **không thay** việc hỏi đúng khả năng deploy vào môi trường cụ thể.

## 24. Cách đọc mismatch do matcher quá chặt hoặc quá lỏng

Một ô Matrix FAIL là kết quả verification, nhưng **nguyên nhân** có thể là:

- Provider thực sự phá hợp đồng.
- Consumer vô tình khóa giá trị mẫu lẽ ra nên dùng type/regex matcher.
- Provider state không tạo đúng dữ liệu `given`.
- Provider target trỏ sai service/cổng/path.
- Test dùng phiên bản Pact/serializer khác với giả định.
- Có lỗi môi trường làm verification fail trước khi so đúng response.

Ví dụ consumer Pact trả response mẫu:

```json
{
  "orderId": "ORD-42",
  "totalAmount": 125000
}
```

Nếu `orderId` là mã thay đổi hợp lệ, exact matching mặc định có thể quá chặt. Dùng regex `^ORD-[0-9]+$` có thể phù hợp **nếu consumer không phụ thuộc đúng một ID**. Nhưng nếu response `orderId` phải trùng ID trong request, nới thành regex rộng có thể che lỗi.

**Matrix cho biết tình trạng bằng chứng; log verification và Pact content giúp giải thích nguyên nhân.** Không nên thay matcher chỉ để biến ô đỏ thành xanh mà không kiểm tra phụ thuộc thực của consumer.

## 25. Phân tích tác động trước khi thay đổi provider

Một checklist phân tích rủi ro trên đồ thị:

1. **Xác định nút bị thay đổi:** `order-service`.
2. **Liệt kê cạnh đi vào nút:** Những consumer dùng order-service.
3. **Xác định loại hợp đồng từng cạnh:** HTTP request/response, asynchronous message, v.v.
4. **Đọc phiên bản consumer cần hỗ trợ** tại `production`, `staging` hoặc tập release tương ứng.
5. **Tìm Matrix entries** của provider candidate với từng Pact đang có hiệu lực.
6. **Phân loại PASS/FAIL/MISSING** từng cạnh.
7. **Điều tra lỗi**, không gộp missing thành fail hoặc pass.
8. **Kiểm tra phụ thuộc đi ra** từ provider nếu code mới phải gọi dịch vụ khác.
9. **Lên thứ tự phát hành và rollback** nếu phải phối hợp nhiều phiên bản.
10. **Xác nhận dữ liệu Broker được cập nhật** sau verification và sau deployment.

Không chỉ nhìn số lượng cạnh. Một consumer duy nhất có yêu cầu bắt buộc vẫn có thể chặn phát hành; nhiều consumer có Pact giống nhau cũng có thể cần phiên bản/môi trường khác nhau.

### Đồ thị rủi ro có thể gắn trạng thái

```mermaid
flowchart LR
    W["checkout 1.7.0"]
    M["mobile 2.5.0"]
    A["admin 1.1.0"]
    O["order 3.3.0 (candidate)"]
    W -->|"FAIL"| O
    M -->|"PASS"| O
    A -->|"MISSING"| O
```

Đồ thị trên chỉ diễn tả dữ liệu giả định ở phạm vi candidate `3.3.0`. Không nên gắn nhãn “order-service đỏ” vĩnh viễn, vì một provider version khác hoặc tập consumer versions khác có thể cho kết quả khác.

## 26. Mất dữ liệu môi trường khiến kết quả bị hiểu sai như thế nào?

Giả sử checkout đã nâng lên `1.8.0` nhưng pipeline quên gọi `record-deployment`. Broker vẫn thấy `checkout 1.7.0` là phiên bản production.

Khi order `3.4.0` định deploy:

- `can-i-deploy` có thể xem xét **consumer cũ** vì thông tin deployment chưa cập nhật.
- Kết quả có thể **chặn một release thực ra hợp lệ** hoặc kiểm tra sai tổ hợp.
- Ngược lại, ghi nhận deployment **sớm** trước khi ứng dụng thực sự đổi có thể **bỏ sót consumer cũ còn đang chạy**.

Vì vậy, **độ chính xác của Matrix phụ thuộc cả quy trình ghi dữ liệu vào Broker**, không chỉ vào code test.

Với rolling deployment, blue/green hoặc canary, có thể có **nhiều phiên bản cùng phục vụ** trong giai đoạn chuyển đổi. Cách ghi nhận môi trường và chính sách tương thích phải phản ánh thực tế ấy, không mặc định mọi service chỉ có một phiên bản trên production mọi lúc.

## 27. Pact Matrix không thay thế monitoring và kiểm thử vận hành

Một bản deploy được `can-i-deploy` cho phép có nghĩa có bằng chứng hợp đồng phù hợp theo dữ liệu Broker và phạm vi truy vấn. Nó **không tự chứng minh**:

- Mọi request production đều thành công.
- API đáp ứng SLO latency, throughput và availability.
- Database migration tương thích với các phiên bản cùng chạy.
- JWT scopes, mTLS, CORS, gateway routing hoặc quyền hạ tầng chính xác.
- Kafka event được publish đúng topic, key, headers và được consumer nhận.
- Retry/idempotency, transaction và outbox vận hành đúng.
- Không có lỗi từ bên thứ ba hoặc môi trường.
- Tất cả client ngoài phạm vi quản lý đã cập nhật.

Pact phải được đặt trong **chiến lược kiểm thử nhiều tầng**. Matrix phục vụ việc giảm rủi ro *breaking contract changes*, không tạo một “chứng nhận an toàn production” toàn diện.

Với hệ Java/Spring, provider verification chạy qua `MockMvcTestTarget` có thể chỉ kiểm tra MVC layer. Nếu team mock repository/service, kết quả pass trong Broker cũng chỉ bảo vệ phạm vi mà bài test thực sự chạy; cần test bổ sung ở tầng appropriate.

## 28. Cách phân biệt đồ thị Pact với dependency graph của APM hoặc service mesh

| Đồ thị | Dữ liệu nguồn | Trả lời được | Giới hạn |
|---|---|---|---|
| **Pact dependency graph** | Pacticipant và hợp đồng đã publish | Ai là consumer/provider có contract? | Không nhất thiết có mọi liên kết runtime |
| **Pact Matrix** | Pact versions + verification results | Cặp version/hợp đồng nào đã được verify? | Không chạy test hay quyết định business policy thay nhóm |
| **APM tracing graph** | Trace/telemetry của request runtime | Những service nào thực sự gọi nhau trong quan sát? | Không nhất thiết biết contract/matching rule |
| **Service mesh graph** | Lưu lượng kết nối qua mesh | Network dependency/traffic giữa workloads | Không tự biết JSON schema/consumer expectations |
| **Dependency inventory/CMDB** | Cấu hình và quản trị hệ thống | Thành phần, owner và quan hệ vận hành | Có thể thiếu kết quả tương thích từng version |

Nếu muốn dựng đồ thị tích hợp đầy đủ, có thể **đối chiếu** Pact graph với APM, OpenTelemetry hoặc inventory nội bộ để phát hiện cạnh runtime chưa được kiểm thử bằng Pact. Nhưng đừng tự suy rằng APM có trace thì Pact Matrix cũng đã có hợp đồng cho cạnh đó.

## 29. Quy trình điều tra khi can-i-deploy trả kết quả không mong đợi

### Trường hợp A: Missing verification

```text
Candidate: order-service 3.4.0 -> production
Required pair: checkout-web 1.7.0 / Pact C-A
Matrix: no matching successful verification found
```

Kiểm tra:

1. Provider pipeline có tải Pact `C-A` không?
2. Selector có bao gồm checkout version đang cần bảo vệ không?
3. `@Provider` name có khớp Pact không?
4. Verification thực sự đã chạy bao nhiêu interaction?
5. Provider result có được publish lên Broker không?
6. Giá trị `pact.provider.version` có đúng `3.4.0` không?
7. Có vấn đề credential, kết nối Broker hoặc publish lỗi bị log lướt qua không?

**Không chạy lại consumer tests rồi giả định thiếu verification đã được giải quyết** nếu provider vẫn chưa xác minh Pact.

### Trường hợp B: Verification failed

Kiểm tra:

- Pact mismatch là field/path/status/header/matcher nào?
- Provider state `given` có được thiết lập qua `@State` không?
- Test target có gọi đúng provider build không?
- Lỗi do behavior thực sự không tương thích hay do fixture/test setup?
- Consumer version fail có đang hoạt động trong target environment không?
- Có thay đổi backward-compatible mà provider có thể thực hiện không?

Không sửa nội dung Pact của một consumer version đang vận hành theo ý muốn provider để “làm sạch” Matrix.

### Trường hợp C: CI xanh nhưng can-i-deploy chặn

Có thể:

- Một verification failure đã được đánh dấu pending.
- Pipeline chỉ verify một subset Pact.
- Chưa publish results.
- Publish dưới sai provider version.
- Thiếu deployment/environment metadata.
- Consumer mới đã publish một hợp đồng mà provider chưa chứng minh đáp ứng.

Hãy đọc Matrix **theo đúng cặp và môi trường**, không so sánh một badge tổng hợp của CI với một dòng trả về từ Broker.

## 30. Đọc một đồ thị tích hợp có cả HTTP và messaging

Đồ thị hoàn chỉnh hơn:

```mermaid
flowchart TD
    WEB["checkout-web 1.7.0"]
    MOB["mobile-app 2.5.0"]
    ORD["order-service 3.2.0"]
    PAY["payment-service 5.1.0"]
    NOT["notification-service 2.0.0"]
    WEB -->|"HTTP: GET /orders"| ORD
    MOB -->|"HTTP: GET /orders"| ORD
    ORD -->|"HTTP: POST /payments"| PAY
    NOT -->|"Message: PaymentCaptured"| PAY
```

Chiều message cần được hiểu rõ: `payment-service` là **producer** phát `PaymentCaptured`, nhưng **notification-service là consumer của event**. Trong cách biểu diễn quan hệ contract, mũi tên vẫn **notification-service → payment-service** vì notification phụ thuộc vào payload producer phát.

Khi muốn nâng `payment-service 5.1.0` lên `5.2.0`:

- Kiểm tra HTTP Pact từ `order-service`.
- Kiểm tra message Pact từ `notification-service`.
- Nếu payment đổi event name, metadata hoặc serializer, đừng chỉ xem Pact HTTP của order.
- Nếu order phải đổi để gọi payment API mới, kiểm tra lại cạnh checkout/mobile → **phiên bản order mới** trước deploy.
- Nếu notification version không còn được hỗ trợ nhưng Broker vẫn ghi deployment, cần cập nhật thông tin vận hành đúng quy trình.

Một **producer** trong messaging thường được xem là **provider** của message contract, dù nó là bên chủ động “gửi” message. Đây là điểm dễ nhầm khi đọc đồ thị.

## 31. Bài tập 1: đánh giá một bản phát hành provider

Cho Matrix giả định:

| Consumer đang ở production | order 3.2.0 | order 3.3.0 | order 3.4.0 |
|---|---|---|---|
| checkout 1.7.0 | PASS | FAIL | MISSING |
| mobile 2.5.0 | PASS | PASS | PASS |
| admin 1.1.0 | PASS | PASS | PASS |

**Câu hỏi 1.** Có thể kết luận `order 3.3.0` tương thích với tất cả consumer production không?

**Đáp án:** Không, vì cặp checkout 1.7.0 ↔ order 3.3.0 FAIL.

**Câu hỏi 2.** `order 3.4.0` có thể được coi là tương thích vì mobile và admin PASS không?

**Đáp án:** Chưa. Cần có bằng chứng tương thích với checkout 1.7.0, hiện là MISSING.

**Câu hỏi 3.** Nếu checkout 1.7.0 đã ngừng hoạt động và chỉ checkout 1.8.0 được deploy, liệu kết quả FAIL cũ có chặn mọi provider deploy mãi không?

**Đáp án:** Không nên suy như vậy. Phải xem **tập consumer versions hiện hành**, cập nhật deployment tracking và kết quả verification phù hợp của checkout 1.8.0. Failure của cặp không còn liên quan không tự là bằng chứng chống mọi tổ hợp mới.

**Câu hỏi 4.** Nếu provider 3.4.0 đã chạy verification PASS với checkout 1.7.0 nhưng Matrix vẫn hiện MISSING?

**Đáp án:** Kiểm tra nơi publish results, provider version được ghi, nội dung Pact mà pipeline verify và selectors. Một test pass local nhưng không publish hoặc publish dưới version khác không đủ làm đầy dữ liệu Broker.

## 32. Bài tập 2: đọc đồ thị phụ thuộc nhiều tầng

Xét các cạnh:

```text
checkout 1.7.0 -> order 3.3.0        FAIL
order 3.3.0    -> payment 5.2.0      PASS
notification 2.0.0 -> payment 5.2.0 PASS
```

**Câu hỏi A.** Payment 5.2.0 có thể tương thích với order 3.3.0 và notification 2.0.0 không?

**Đáp án:** Có bằng chứng PASS cho hai cạnh đó trong ví dụ.

**Câu hỏi B.** Hệ thống checkout → order → payment chắc chắn tương thích end-to-end không?

**Đáp án:** Không. Cạnh checkout → order FAIL. PASS trên hai cạnh khác không có tính bắc cầu để sửa lỗi đó.

**Câu hỏi C.** Nếu notification 2.0.0 xử lý PaymentCaptured qua Kafka nhưng message Pact chỉ verify payload factory, có thể kết luận topic/key/consumer delivery hoàn toàn chính xác không?

**Đáp án:** Không. Cần kiểm thử adapter/broker nếu các yếu tố ấy là yêu cầu hệ thống.

**Câu hỏi D.** Dấu FAIL có nên được sửa bằng cách đổi `@Pact` consumer đã công bố thành body ít field hơn?

**Đáp án:** Chỉ khi thay đổi phản ánh **nhu cầu consumer thật** và được publish cùng phiên bản ứng dụng mới phù hợp. Không nên sửa một hợp đồng đã công bố cho consumer cũ đang chạy chỉ để hợp thức hóa provider build mới.

## 33. Câu hỏi thường gặp

**1. Pact Matrix là một tệp nằm trong repository không?**

Không theo mô hình thông thường. Matrix là tập thông tin/quan hệ tương thích được Pact Broker duy trì từ Pact, versions và provider verification results. Cách duyệt, lọc và trình bày trên giao diện/API có thể khác theo phiên bản.

**2. Một Pact PASS có chứng minh mọi consumer đều tương thích không?**

Không. Chỉ những consumer Pact/version được chọn và thực sự có kết quả phù hợp.

**3. Provider đã PASS với Pact cũ nhưng consumer publish Pact mới. Có cần xác minh lại không?**

Nếu nội dung Pact mới khác, cần bằng chứng tương thích thích hợp cho nội dung/phiên bản mới. Không lấy PASS cũ làm bảo đảm tự động.

**4. Tại sao `can-i-deploy` cần environment?**

Vì cùng một candidate version có thể an toàn với các versions ở staging nhưng chưa an toàn với versions vẫn đang chạy production.

**5. Vì sao build provider xanh nhưng can-i-deploy báo không an toàn?**

Có thể thiếu result, wrong version, incomplete selectors hoặc verification failure pending. Đọc chi tiết theo cạnh và environment.

**6. Pact graph có chứa mọi dịch vụ trong hệ thống không?**

Không bảo đảm. Nó mô tả những quan hệ có Pact được quản lý; runtime có thể có nhiều phụ thuộc khác.

**7. Nếu client mobile không thể nâng cấp cưỡng bức thì sao?**

Cần có chính sách hỗ trợ các client versions còn sử dụng, cách đại diện chúng trong Broker/release tracking và hợp đồng/backward compatibility phù hợp.

**8. Một service vừa là provider vừa là consumer thì biểu diễn thế nào?**

Nó có cạnh đi vào (những consumer dùng nó) và cạnh đi ra (những provider mà nó tiêu thụ), như `order-service` trong ví dụ.

**9. Có nên xem “thiếu kết quả” như “đã thất bại” không?**

Về quyết định deploy theo chính sách yêu cầu bằng chứng, cả hai có thể khiến release chưa được chấp nhận; nhưng về kỹ thuật **MISSING** nghĩa là chưa có bằng chứng, **FAIL** nghĩa là đã có một verification không thành công. Cách sửa khác nhau.

**10. Nếu có PASS trong Matrix thì có cần quan sát production sau release không?**

Có. Matrix bảo vệ một loại tương thích giao diện; khả năng hoạt động và chất lượng vận hành còn nhiều khía cạnh khác.

## 34. Checklist đọc Pact Matrix trước khi ra quyết định

- [ ] Đã xác định **pacticipant và version candidate** muốn triển khai.
- [ ] Đã xác định **environment đích** và tập versions đang/ sẽ cùng tồn tại.
- [ ] Đã biết chiều consumer → provider của từng cạnh, kể cả message Pact.
- [ ] Đã kiểm tra consumer versions được publish đúng build/branch.
- [ ] Đã kiểm tra provider verification dùng **đúng Pact content** và **đúng provider version**.
- [ ] Đã xem cả **PASS, FAIL và MISSING**, không chỉ ô xanh.
- [ ] Đã phân biệt “latest trên branch” với “deployed ở production”.
- [ ] Đã đọc phạm vi selectors, pending/WIP và số interaction thực được verify.
- [ ] Đã kiểm tra provider state/test target đủ đại diện cho hệ thống được tuyên bố kiểm chứng.
- [ ] Đã điều tra từng failure quan trọng ở cấp request/response/matcher hoặc message payload/metadata.
- [ ] Đã kiểm tra quan hệ đa chiều: provider candidate tương thích với mọi consumer liên quan và provider dependencies của nó có bằng chứng riêng.
- [ ] Không suy PASS của cạnh này qua cạnh khác hoặc qua provider version khác.
- [ ] Đã dùng can-i-deploy cho phiên bản chính xác và môi trường chính xác.
- [ ] Đã ghi nhận deployment **sau** khi triển khai thành công để dữ liệu môi trường không bị sai.
- [ ] Đã tính đến rolling deployment, old mobile clients, các version cần hỗ trợ và rollback.
- [ ] Đã bổ sung những test khác cho security, database, TLS, messaging adapter, broker và runtime behavior mà Pact không bao phủ.
- [ ] Đã bảo vệ credential Pact Broker bằng secret/config, không đưa token vào repository.
- [ ] Đã lưu hoặc dẫn lại bằng chứng Matrix và quyết định deploy để người khác truy vết được.

**Ghi nhớ:** **Pact Matrix không phải bảng “service nào xanh” mà là tập bằng chứng tương thích có phạm vi phiên bản**. Mỗi cạnh trong đồ thị biểu diễn một quan hệ consumer → provider; mỗi kết quả trong Matrix trả lời điều gì đã được xác minh **giữa những phiên bản và nội dung hợp đồng cụ thể**. Đọc Matrix đúng nghĩa là đặt nó vào ngữ cảnh branch, deployment, environment, pending/WIP và tập consumer còn hoạt động. Kết hợp Pact Broker, provider verification thực, can-i-deploy và record-deployment giúp các nhóm Java/Spring phát hiện thay đổi phá vỡ tích hợp trước khi phát hành — mà không nhầm “chưa biết” với “đã an toàn”.
