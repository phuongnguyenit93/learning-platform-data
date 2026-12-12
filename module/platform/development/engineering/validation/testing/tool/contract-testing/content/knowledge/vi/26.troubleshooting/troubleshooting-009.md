# can-i-deploy chưa có kết quả hoặc dùng sai phiên bản ứng dụng

## 1. Nhận diện vấn đề

Trong quy trình Pact, consumer có thể tạo Pact file và publish lên Pact Broker; provider có thể chạy verification. Tuy vậy, đến bước release gate, lệnh can-i-deploy có thể báo chưa đủ dữ liệu, không tìm thấy verification phù hợp hoặc candidate không tương thích với phiên bản đang chạy ở môi trường đích. Một trường hợp khó phát hiện hơn là lệnh trả về kết quả xanh nhưng pipeline đang kiểm tra nhầm version của ứng dụng.

Ví dụ, provider build product-provider có version p-8f31c2a đã được verify, nhưng pipeline chuẩn bị deploy artifact p-91a77d0. Nếu pipeline dùng version cũ khi hỏi Broker, kết quả xanh chỉ chứng minh artifact cũ có bằng chứng tương thích. Artifact mới vẫn chưa được kiểm tra.

Một tình huống khác: consumer publish Pact với version là Git SHA, nhưng provider verification lại được publish dưới một version Maven hoặc image tag khác. Broker nhìn thấy các version khác nhau và không thể ghép bằng chứng theo cách nhóm mong muốn.

**can-i-deploy là quyết định dựa trên Pact, verification results và trạng thái deployment đã ghi trong Broker. Nó không tự suy ra artifact mà pipeline định phát hành, cũng không tự biết version nào đang chạy nếu deployment metadata chưa được cập nhật.**

Trong module ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING, bài này giúp chẩn đoán các vấn đề ở bước release gate: thiếu Pact/verification, sai participant, sai version, sai branch/environment hoặc deployment record không phản ánh thực tế. Mục tiêu là làm cho quyết định triển khai gắn với đúng ứng dụng và đúng artifact.

Sau bài này, bạn có thể:

1. Phân biệt Pacticipant, application version, Pact content và deployment record.
2. Xác định vì sao can-i-deploy trả về Unknown hoặc không đủ verification.
3. Tìm lỗi khi provider verification đã chạy nhưng Broker không ghi nhận đúng.
4. Chọn đúng version và target environment khi hỏi Broker.
5. Cập nhật deployment record đúng thời điểm.
6. Truy vết version từ commit, image/artifact đến Pact Broker.
7. Thiết kế CI/CD không dùng nhầm version đã verify hoặc đánh dấu deployment quá sớm.

## 2. can-i-deploy thực sự kiểm tra điều gì?

Pact Broker lưu các Pact được publish, provider verification results và thông tin version/branch/deployment của các ứng dụng tham gia. Lệnh can-i-deploy hỏi liệu một Pacticipant version cụ thể có thể được triển khai tới một môi trường hay không, dựa trên các tương tác liên quan và bằng chứng verification mà Broker đang có.

Ví dụ kiểm tra provider candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production
```

Lệnh hỏi: version p-91a77d0 của participant product-provider có thể được triển khai vào environment production theo dữ liệu Broker hiện có không?

Kết quả phụ thuộc vào:

- Pacticipant name được dùng nhất quán khi publish Pact, publish verification và record deployment.
- Version candidate có đúng là version của artifact sắp triển khai.
- Consumer/provider versions nào được ghi nhận đang deployed/released trong environment.
- Pact nào liên quan đến các versions đó.
- Provider verification có tồn tại cho đúng Pact content và provider version cần xét hay không.
- Kết quả verification là success hay failure.
- Selector/policy đang chọn những Pact versions nào.

can-i-deploy không chạy test trực tiếp, không truy cập cluster để kiểm tra image đang chạy và không xác minh checksum của file sẽ deploy. Nó đánh giá metadata và verification evidence đã được đưa vào Broker.

### Phân biệt các khái niệm

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Pacticipant | product-provider | Tên ứng dụng/service trong Broker |
| Pacticipant version | p-91a77d0 | Định danh một build/version cụ thể |
| Pact content | Consumer/provider interaction trong Pact file | Cam kết request/response được publish |
| Verification result | Provider version đã verify một Pact | Bằng chứng provider đáp ứng Pact content |
| Branch | main, release/2.x | Nhánh source code gắn với version |
| Environment | production, staging | Nơi ứng dụng được record là đang deployed |
| Deployment record | product-provider version p-91a77d0 ở production | Trạng thái version thực tế được ghi trong Broker |

Một branch không phải version. Một environment không phải branch. Một Pact file không phải application artifact. Nhầm lẫn giữa các định danh này là nguyên nhân phổ biến khiến can-i-deploy kiểm tra nhầm dữ liệu.

## 3. Version phải nhận diện đúng artifact sắp deploy

Đây là nguyên tắc quan trọng nhất:

**Version được dùng khi publish verification và hỏi can-i-deploy phải nhận diện chính xác build/artifact mà pipeline chuẩn bị triển khai.**

Ví dụ một pipeline provider:

```text
Git commit:       91a77d0...
Application:      product-provider
Pacticipant ver:  p-91a77d0
Container image:  registry.example/product-provider:p-91a77d0
Artifact digest:  sha256:...
```

Các bước phải cùng tham chiếu p-91a77d0:

1. Build application từ commit đó.
2. Chạy provider verification trên đúng build đó.
3. Publish verification result với provider version p-91a77d0.
4. Gọi can-i-deploy cho participant product-provider và version p-91a77d0.
5. Deploy chính image/artifact được tạo từ commit đó.
6. Sau khi deploy thành công, record version p-91a77d0 vào environment.

Nếu bước 2 verify p-8f31c2a nhưng bước 4 hỏi p-91a77d0, Broker không nên coi hai version là cùng một ứng dụng build. Dù source code chỉ khác một commit nhỏ, bằng chứng không tự chuyển từ version này sang version kia.

### Không dùng version có thể thay đổi nội dung

Tránh dùng các nhãn không bất biến làm version duy nhất:

- latest
- dev
- snapshot nếu artifact được ghi đè
- Tên branch như main làm version ứng dụng
- Tag container có thể được push lại với digest khác

Branch/tag có thể được lưu làm metadata để chọn Pact version, nhưng application version cần định danh build bất biến, ví dụ commit SHA, build number duy nhất hoặc version artifact không bị tái sử dụng.

### Dùng Git SHA hay semantic version?

| Chiến lược | Ưu điểm | Lưu ý |
|---|---|---|
| Full Git SHA | Liên kết trực tiếp tới source commit, khó trùng | Cần giữ cùng quy ước ở tất cả pipeline |
| Build ID duy nhất | Dễ nối với CI run và artifact | Phải truy ngược được về commit |
| Semantic version bất biến | Dễ đọc và phù hợp release | Không tái sử dụng version; build metadata cần rõ |
| Image tag cộng digest | Gắn với container image | Tag có thể mutable; digest mới là định danh nội dung image |

Có thể dùng commit SHA làm Pacticipant version và tag image cùng SHA. Lưu thêm artifact digest để xác minh pipeline deploy đúng bytes đã được kiểm tra.

## 4. Vì sao Broker không có verification result?

Một Pact được publish không đồng nghĩa provider đã verify Pact đó. Consumer pipeline có thể đã tạo Pact và publish thành công, nhưng provider verification chưa chạy hoặc chạy nhưng không publish kết quả.

Các nguyên nhân thường gặp:

1. Provider verification task không được chạy trong CI.
2. Test chạy local nhưng không publish verification result.
3. Provider test thất bại trước khi tới bước publish.
4. Provider verification publish sai Pact Broker URL hoặc credentials.
5. Verification được publish dưới sai provider name.
6. Provider version trong metadata không trùng version mà can-i-deploy hỏi.
7. Consumer publish Pact mới sau lần provider verification trước đó; Pact content đã thay đổi nên cần verify lại.
8. Pipeline verify branch/consumer version khác với version đang được chọn cho target environment.
9. Pact được publish nhưng provider selector không chọn version đó.

### Kiểm tra theo thứ tự

**Bước 1 — Xác nhận Pact đã được publish.** Tìm consumer participant và consumer version; xác nhận Pact Broker hiển thị Pact content/version mong đợi.

**Bước 2 — Xác nhận provider verification đã chạy.** Xem test report của provider build và log publish result. Một test xanh trong CI nhưng không gửi kết quả lên Broker vẫn không tạo verification evidence ở đó.

**Bước 3 — Xác nhận verification trỏ đúng Pact.** Provider verification phải tải hoặc nhận đúng Pact content đã publish. Nếu consumer publish Pact mới, verification cũ không tự động chứng minh Pact mới tương thích.

**Bước 4 — Xác nhận provider participant và version.** Tên provider và version publish trong verification phải trùng với định danh ứng dụng mà pipeline dùng trong release gate.

**Bước 5 — Xác nhận target environment và consumer versions.** Một Pact có thể đã được verify cho consumer version mới nhưng environment đích vẫn đang chạy consumer version cũ.

### Không nhầm thiếu bằng chứng với bằng chứng thất bại

| Trạng thái quan sát | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Verification chưa tồn tại | Broker chưa có bằng chứng cho cặp Pact/provider cần xét | Chạy provider verification và publish |
| Verification đang pending/chưa hoàn tất | Quy trình xác minh chưa có kết quả cuối | Kiểm tra pipeline/job đang chạy và trạng thái publish |
| Verification thành công | Provider version đáp ứng Pact content đã verify | Tiếp tục kiểm tra version/environment |
| Verification thất bại | Có bằng chứng provider không đáp ứng Pact | Điều tra mismatch, sửa provider hoặc thỏa thuận contract |
| Verification có nhưng gắn version khác | Bằng chứng thuộc build khác | Verify đúng candidate version |
| Pact content đã thay đổi | Kết quả cũ có thể không áp dụng cho Pact mới | Verify lại nội dung mới |

Khi can-i-deploy không thể xác định tương thích vì thiếu verification, không được diễn giải thành không có breaking change. Đó là trạng thái chưa đủ bằng chứng; release gate nên giữ candidate lại cho tới khi có kết quả.

## 5. Pacticipant name không nhất quán

Pact Broker nhận diện các ứng dụng bằng tên participant. Nếu consumer publish Pact dưới tên checkout-service nhưng provider test hoặc pipeline dùng checkout, Broker có thể xem đó là hai participant khác nhau.

Một số dạng sai lệch:

- product-provider so với productProvider.
- checkout-service so với checkout_service.
- Tên service Kubernetes khác tên Pacticipant.
- Tên module Gradle/Maven bị dùng nhầm làm participant name.
- Provider verification khai báo provider name khác tên đã được dùng trong Pact.

### Quy tắc đặt tên

Tạo một quy ước tên ổn định cho từng ứng dụng và sử dụng ở:

- Pact consumer/provider declaration.
- Cấu hình publish Pact.
- Provider verification.
- can-i-deploy.
- record-deployment.
- Branch/version metadata và báo cáo release.

Không suy participant name từ tên artifact một cách tự phát ở từng pipeline. Lưu tên chính thức trong cấu hình dự án hoặc biến pipeline được quản lý tập trung.

Ví dụ:

```text
PACT_CONSUMER_NAME=checkout-service
PACT_PROVIDER_NAME=product-provider
PACT_PROVIDER_VERSION=91a77d0
PACT_ENVIRONMENT=production
```

Tên ví dụ cần được thay bằng định danh thật của dự án. Điều quan trọng là mọi bước dùng cùng giá trị, không tự viết lại tên theo convention khác nhau.

## 6. Kiểm tra sai version ở từng bước publish

Một quy trình Pact có ít nhất hai luồng version:

- Consumer publish Pact với consumer application version.
- Provider verification publish kết quả với provider application version.

Ví dụ:

| Thành phần | Participant | Version |
|---|---|---|
| Consumer build | checkout-service | c-2a6e190 |
| Provider build | product-provider | p-91a77d0 |
| Pact content | checkout-service → product-provider | Gắn với consumer version c-2a6e190 |
| Verification | product-provider xác minh Pact đó | Gắn với provider version p-91a77d0 |

Nếu provider test chạy trên image p-91a77d0 nhưng publish verification với p-8f31c2a, Broker sẽ lưu bằng chứng dưới version khác. Lệnh can-i-deploy hỏi p-91a77d0 có thể vẫn báo thiếu verification.

### Version consumer cũng phải đúng

Nếu consumer pipeline build version c-2a6e190, nhưng publish Pact dưới version c-main, Broker có thể chọn Pact version khác với artifact consumer đang triển khai. Khi record deployment consumer, phải ghi đúng version mà Pact đã publish.

Đừng dùng một biến APP_VERSION dùng chung cho cả consumer và provider trong monorepo nếu hai ứng dụng build độc lập. Mỗi Pacticipant cần version riêng, dù chúng có thể được tạo từ cùng commit.

### Pact content thay đổi nhưng consumer version không đổi

Một consumer version nên đại diện cho một build/Pact content bất biến. Nếu pipeline publish Pact mới với cùng version đã dùng trước đó, việc truy vết và chọn verification sẽ trở nên mơ hồ hoặc bị Broker từ chối tùy policy. Hãy tạo version mới khi nội dung consumer build thay đổi, hoặc bảo đảm version đã publish không bị tái sử dụng.

## 7. Dùng đúng can-i-deploy cho đúng environment

Ví dụ lệnh kiểm tra provider candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production
```

Ví dụ kiểm tra consumer candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version c-2a6e190 \
  --to-environment production
```

Hai lệnh hỏi hai participant khác nhau. Candidate provider phải tương thích với consumer versions liên quan trong environment; candidate consumer phải tương thích với provider versions liên quan trong environment.

### Environment phải được cấu hình và cập nhật

Broker cần biết version nào đang được triển khai ở environment. Nếu team dùng environment-aware deployment records:

```bash
pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-8f31c2a \
  --environment production
```

Lệnh trên là ví dụ ghi nhận version provider cũ đang chạy production. Chỉ record deployment sau khi deploy thành công; không record candidate trước khi rollout hoàn tất.

Nếu environment không có deployment record hoặc record bị cũ, can-i-deploy có thể đánh giá sai tập consumer/provider versions đang hoạt động. Khi đó:

1. Kiểm tra tên environment chính xác.
2. Kiểm tra participant và version hiện đang chạy thực tế.
3. Đối chiếu deployment record trong Broker.
4. Sửa metadata bằng quy trình record/undeploy phù hợp với trạng thái thực tế.
5. Chạy lại can-i-deploy cho đúng candidate.

### Không nhầm branch với environment

main là branch; production là environment. Branch selectors giúp chọn Pact versions theo nhánh phát triển. Environment records giúp Broker biết ứng dụng nào đang chạy ở đâu. Dùng branch name ở vị trí environment hoặc dùng environment name làm version sẽ khiến lựa chọn không phản ánh đúng deployment.

## 8. Branch selectors và latest version có thể chọn nhầm Pact

Pact Broker có thể sử dụng branch metadata và selectors để quyết định những Pact versions nào cần verify. Nếu branch không được publish nhất quán, Broker có thể không chọn đúng consumer version mà team nghĩ đang được kiểm tra.

Ví dụ:

```text
checkout-service
  branch: main
  version: c-2a6e190

product-provider
  branch: main
  version: p-91a77d0
```

Những điểm cần xác minh:

- Consumer Pact publish có branch metadata đúng không?
- Provider verification có gắn provider version và branch tương ứng không?
- Selector đang chọn latest from main, deployed/released versions hay tất cả versions cần hỗ trợ?
- Environment đích có deployment records đầy đủ không?
- Có Pact mới hơn được publish trên branch khác nhưng chưa được verify không?

Không dùng latest làm application version. Selector latest from branch là quy tắc chọn Pact version; nó không thay thế định danh build bất biến khi deploy.

### Deployed/released selectors và environment

Với release gate, mục tiêu thường là kiểm tra candidate với các phiên bản liên quan đang deployed/released, thay vì chỉ kiểm tra Pact mới nhất của một branch. Cấu hình selectors phụ thuộc cách nhóm quản lý branch, release và Broker version. Hãy ghi rõ policy và kiểm tra danh sách version thực sự được chọn trong output của lệnh.

Nếu một consumer cũ vẫn chạy production nhưng deployment record đã bị xóa hoặc ghi nhầm, candidate provider có thể được kiểm tra với một tập Pact không đầy đủ. Đây là lý do record deployment là dữ liệu vận hành quan trọng, không phải thủ tục hậu triển khai tùy chọn.

## 9. Quy trình chẩn đoán khi can-i-deploy trả Unknown hoặc NO

Đọc output của can-i-deploy trước khi chạy lại lệnh. Phân biệt:

- Thiếu Pact hoặc không tìm thấy participant.
- Không có provider verification cho Pact cần xét.
- Verification đang pending.
- Verification đã fail.
- Candidate version không trùng version được verify.
- Consumer/provider deployment metadata không phản ánh environment.
- Selector đang chọn Pact version khác dự kiến.

Một trình tự điều tra thực tế:

### Bước 1 — Ghi lại câu hỏi chính xác

Thu thập:

- Participant được hỏi.
- Candidate version.
- Target environment.
- Branch/tag metadata nếu có.
- Broker URL và thời điểm truy vấn.
- Output đầy đủ của can-i-deploy.

Không chỉ chụp dòng YES/NO; phần giải thích matrix thường chỉ ra Pacticipant/version nào thiếu hoặc không tương thích.

### Bước 2 — Xác nhận artifact candidate

Đối chiếu version trong lệnh với:

- Git commit của build.
- Image tag và image digest.
- Maven/Gradle artifact version.
- Build ID và test report.

Nếu khác nhau, dừng release và xác định version đúng trước.

### Bước 3 — Xác nhận Pact được publish

Kiểm tra consumer participant/version và Pact content. Nếu consumer build mới nhưng Pact vẫn mang version cũ, pipeline có thể đang publish sai biến.

### Bước 4 — Xác nhận provider verification

Tìm kết quả provider verification cho đúng consumer Pact content và provider candidate version. Kiểm tra provider build đã publish result lên đúng Broker chưa.

### Bước 5 — Xác nhận environment matrix

Kiểm tra deployment records của consumer/provider trong environment đích. Đối chiếu với hệ thống triển khai thực tế, không chỉ với branch name.

### Bước 6 — Chạy lại release gate

Sau khi đã sửa dữ liệu/verification, gọi can-i-deploy lại với cùng candidate artifact version và environment. Không tạo một version giả mới chỉ để làm cho lệnh xanh.

## 10. Ví dụ lỗi: provider verify một version, deploy version khác

Giả sử CI có các biến:

```text
BUILD_COMMIT=91a77d0
TESTED_PROVIDER_VERSION=91a77d0
IMAGE_TAG=91a77d0
PACT_PROVIDER_VERSION=8f31c2a
```

Provider tests thực tế chạy trên commit 91a77d0 nhưng bước publish verification dùng PACT_PROVIDER_VERSION=8f31c2a. Sau đó release gate hỏi:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version 91a77d0 \
  --to-environment production
```

Broker không tìm thấy verification cho version 91a77d0 vì kết quả được gắn với 8f31c2a.

### Cách sửa

Dùng một biến duy nhất cho version provider của build:

```text
PACT_PROVIDER_VERSION=GIT_COMMIT_SHA
IMAGE_TAG=GIT_COMMIT_SHA
```

Trong pipeline thật, gán giá trị đã resolve rõ ràng thay vì đặt một chuỗi tên biến vào biến khác. Sau đó:

1. Chạy lại provider verification trên artifact được build từ 91a77d0.
2. Publish result với provider version 91a77d0.
3. Xác nhận Broker hiển thị verification mới.
4. Chạy can-i-deploy với version 91a77d0.
5. Deploy đúng image digest tương ứng.
6. Record deployment sau khi rollout thành công.

Không sửa metadata của verification cũ để giả vờ nó thuộc build mới. Bằng chứng phải gắn với artifact thực sự đã chạy test.

## 11. Ví dụ lỗi: consumer Pact mới nhưng provider verification cũ

Consumer version c-204 publish Pact P1. Provider version p-100 verify P1 thành công. Sau đó consumer thay đổi interaction và publish Pact P2 với version c-219. Provider verification P1 không chứng minh P2 tương thích.

Ma trận:

| Consumer Pact | Provider version | Verification |
|---|---|---|
| c-204 / P1 | p-100 | PASS |
| c-219 / P2 | p-100 | Chưa có |

Nếu candidate consumer c-219 cần deploy, Broker phải có bằng chứng provider version đang chạy tương thích với P2. Nếu candidate provider cần deploy, provider candidate phải verify các Pact của consumer versions còn liên quan.

### Cách xử lý

1. Xác định Pact content mới P2 đã được publish đúng consumer version chưa.
2. Chạy provider verification trên provider build thích hợp với P2.
3. Publish kết quả lên Broker với provider version thực tế.
4. Xác nhận matrix có verification cho P2.
5. Chạy lại can-i-deploy cho candidate và environment.

Không dựa vào việc P1 và P2 chỉ khác một field nhỏ. Pact Broker kiểm tra bằng chứng theo Pact content/version; nhóm phải xác minh nội dung mới.

## 12. Deployment records: ghi nhận đúng thời điểm

Một release flow có ba thời điểm:

1. **Trước deploy:** hỏi can-i-deploy cho candidate version và environment.
2. **Deploy:** rollout artifact đã được kiểm tra.
3. **Sau deploy thành công:** ghi nhận deployment vào Broker.

Ví dụ:

```bash
pact-broker can-i-deploy \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --to-environment production

# Deploy chính artifact đã được kiểm tra.

pact-broker record-deployment \
  --pacticipant product-provider \
  --version p-91a77d0 \
  --environment production
```

Đoạn trên là trình tự minh họa; lệnh deploy thực tế phụ thuộc nền tảng. Chỉ chạy record-deployment sau khi rollout thành công theo định nghĩa deployment của tổ chức. Nếu rollout thất bại hoặc rollback, deployment record phải phản ánh version thực tế cuối cùng.

### Vì sao record quá sớm nguy hiểm?

Nếu record candidate trước khi deploy, Broker có thể tin rằng candidate đang chạy trong environment. Những lần can-i-deploy sau có thể đánh giá consumer/provider compatibility dựa trên trạng thái chưa từng xảy ra, dẫn tới quyết định sai.

### Rollback

Nếu deploy p-91a77d0 thất bại và rollback về p-8f31c2a, deployment metadata phải phản ánh version thực tế đang chạy. Không giữ record candidate chỉ vì pipeline đã qua can-i-deploy. Ghi nhận rollback/undeploy theo workflow Broker và nền tảng đang dùng.

## 13. Kiểm tra lỗi cấu hình Broker và credentials

Thiếu kết quả đôi khi không phải lỗi version:

- Pipeline trỏ tới Broker URL khác môi trường.
- Consumer publish vào Broker staging, provider verification publish vào Broker production.
- API token không có quyền đọc Pact hoặc publish verification.
- Network/auth failure khiến publish result bị bỏ qua.
- Job dùng credentials hết hạn hoặc secret sai scope.

Kiểm tra:

1. Broker URL giống nhau giữa publish Pact, provider verification và can-i-deploy.
2. Credentials có quyền tương ứng: publish Pact, publish verification, read matrix và record deployment.
3. Log không lộ token/password.
4. Lỗi publish phải làm pipeline fail; không được swallow exception rồi tiếp tục can-i-deploy như thể đã có evidence.
5. Environment name được tạo/đăng ký theo quy ước Broker đang dùng.

Nếu lệnh can-i-deploy không kết nối được Broker, đó là lỗi truy cập/infra, không phải kết quả tương thích. Không diễn giải lỗi mạng thành YES.

## 14. Thiết kế biến version thống nhất trong CI/CD

Một pipeline nên có một nguồn version duy nhất cho mỗi participant. Ví dụ cấu hình GitHub Actions:

```yaml
env:
  PROVIDER_NAME: product-provider
  PROVIDER_VERSION: GIT_COMMIT_SHA
  TARGET_ENVIRONMENT: production
```

Đây là cấu trúc minh họa; trong workflow thực, PROVIDER_VERSION cần được gán giá trị commit SHA đã resolve ở job build. Không để các job tự tính version theo những quy tắc khác nhau.

Quy tắc:

- Tính version một lần từ commit/build metadata.
- Truyền cùng giá trị cho provider verification, can-i-deploy, image tag và deployment record.
- Consumer có version độc lập; không dùng chung biến version provider.
- Lưu image digest/artifact checksum để chứng minh đúng artifact.
- Không tái sử dụng version đã publish cho nội dung khác.
- Gắn branch metadata riêng với application version.

### Bảng mapping version

| Pipeline field | Pact Broker field/usage | Ví dụ |
|---|---|---|
| PROVIDER_NAME | Pacticipant name | product-provider |
| PROVIDER_VERSION | Provider application version | 91a77d0 |
| CONSUMER_NAME | Consumer Pacticipant | checkout-service |
| CONSUMER_VERSION | Consumer application version | c-2a6e190 |
| GIT_BRANCH | Branch metadata | main |
| TARGET_ENVIRONMENT | Deployment environment | production |
| IMAGE_DIGEST | Artifact identity outside Broker | sha256:... |

Broker version không thay thế artifact digest. Hai dữ liệu này bổ sung nhau: version liên kết Pact/verification/deployment, digest nhận diện nội dung image.

## 15. Checklist trước khi tin kết quả can-i-deploy

Trước khi phát hành:

- [ ] Pacticipant name trong publish, verify, can-i-deploy và deployment record nhất quán.
- [ ] Consumer và provider có version độc lập, bất biến.
- [ ] Candidate version là version của artifact chuẩn bị deploy.
- [ ] Pact được publish với consumer version đúng.
- [ ] Provider verification chạy trên candidate provider build.
- [ ] Verification được publish lên đúng Broker và gắn đúng provider version.
- [ ] Pact content được verify là Pact content đang được chọn.
- [ ] Branch metadata/selectors chọn đúng Pact versions cần hỗ trợ.
- [ ] Target environment tồn tại và có deployment records chính xác.
- [ ] can-i-deploy được gọi cho đúng participant, version và environment.
- [ ] Kết quả Unknown/missing không bị coi là PASS.
- [ ] Deploy chính artifact/digest đã được kiểm tra.
- [ ] record-deployment chỉ chạy sau rollout thành công.
- [ ] Rollback cập nhật deployment state theo version thực tế.

## 16. Bài thực hành chẩn đoán

Giả lập một pipeline với:

```text
Consumer: checkout-service
Consumer version: c-219
Provider: product-provider
Provider version: p-91a77d0
Target environment: production
```

Tạo các tình huống:

1. Consumer publish Pact P2 nhưng provider mới chỉ verify P1.
2. Provider verify đúng build nhưng publish result dưới version p-8f31c2a.
3. can-i-deploy hỏi p-91a77d0.
4. Broker URL ở provider verification khác Broker URL ở release job.
5. Deployment record production vẫn trỏ provider version cũ dù artifact mới đã rollout.
6. Candidate dùng image tag mới nhưng digest thực tế là image cũ.
7. Selector chỉ chọn Pact từ branch main trong khi production còn consumer release từ branch release/1.x.
8. Pipeline record deployment trước khi rollout hoàn tất rồi rollout thất bại.

Với mỗi tình huống:

- Đọc output và xác định dữ liệu nào thiếu/sai.
- Đối chiếu participant, Pact content, version và environment.
- Xác định bước publish/verify/record cần chạy lại hoặc sửa.
- Chỉ chạy can-i-deploy sau khi metadata đã phản ánh đúng candidate và target.
- Ghi bằng chứng version/digest và kết quả verification.

### Ma trận kết quả thực hành

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| P2 chưa được verify | Missing/unknown verification | Verify Pact P2 và publish result |
| Provider version sai | Verification nằm ở version khác | Verify/publish với đúng candidate version |
| Broker URL không đồng nhất | Pact hoặc result không xuất hiện ở cùng Broker | Sửa cấu hình endpoint/credentials |
| Environment record cũ | Matrix chọn nhầm version đang deployed | Đồng bộ record với trạng thái thực tế |
| Image tag trỏ digest sai | Broker version đúng nhưng artifact không đúng | Dừng deploy, xác minh digest và build |
| Selector bỏ consumer cũ | Matrix thiếu Pact đang deployed | Sửa branch/deployed selector policy |
| Record quá sớm | Broker cho rằng candidate đã deployed | Cập nhật deployment state sau rollback/rollout |

## 17. Tự đánh giá

Bạn hoàn thành bài khi có thể giải thích:

1. can-i-deploy kiểm tra dữ liệu nào và không kiểm tra điều gì?
2. Vì sao verification PASS của provider version cũ không chứng minh version candidate mới an toàn?
3. Vì sao Pact content mới cần verification mới?
4. Participant name khác artifact name có thể gây vấn đề gì?
5. Branch selector khác target environment như thế nào?
6. Khi nào record-deployment được chạy?
7. Vì sao record candidate trước rollout có thể làm matrix sai?
8. Cách nối Pacticipant version với commit, image tag và digest là gì?
9. Nếu Broker không có verification, vì sao không thể coi đó là tương thích?
10. Làm thế nào bảo đảm can-i-deploy xét các consumer versions đang thực sự hoạt động?

**Điểm cốt lõi:** can-i-deploy chỉ đáng tin khi Pact, verification, participant/version và deployment metadata cùng chỉ tới đúng ứng dụng và đúng build. Khi thiếu kết quả, hãy lần theo Pact content → provider verification → version → environment record; khi dùng sai version, sửa nguồn định danh và chạy lại bằng chứng trên artifact candidate. Chỉ deploy artifact đã được kiểm tra, rồi mới record deployment sau khi rollout thành công.
