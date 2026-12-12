# Selector chọn sai nhánh hoặc bỏ sót hợp đồng đã triển khai

Một pipeline contract testing có thể chạy xanh dù chưa xác minh đủ các hợp đồng đang bảo vệ production. Nguyên nhân thường không nằm ở matcher hay provider code mà ở **selector**: cấu hình truy vấn Pact Broker chỉ lấy pact từ một nhánh, một tag hoặc một tập version nhất định. Nếu selector bỏ sót consumer version đang được triển khai, provider verification không chạy interaction đó; kết quả xanh chỉ chứng minh những pact đã được chọn đều pass.

Trong Java/Spring, tình huống này dễ xuất hiện khi nhóm dùng Pact JVM để xác minh provider, Pact Broker để lưu pact và verification results, đồng thời phát triển theo nhiều nhánh `main`, `feature/*`, `release/*`. Một selector chỉ lấy main branch có thể bỏ sót consumer đang chạy ở production từ release branch. Ngược lại, selector lấy latest pact của mọi nhánh có thể kéo vào một contract thử nghiệm chưa được triển khai và làm build release nhiễu.

Bài học thuộc chương **Chẩn đoán sự cố** trong module thực hành contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Trọng tâm là chọn đúng consumer versions trong provider verification, giữ branch/version/deployment metadata chính xác, nhận biết selector bỏ sót hợp đồng và phân biệt việc chọn pact với quyết định `can-i-deploy`.

Sau bài này, bạn có thể:

- Xác định selector nào quyết định pact được tải về để provider verification.
- Phân biệt `branch`, `mainBranch`, `matchingBranch`, `deployed`, `released`, `deployedOrReleased` và `environment`.
- Giải thích vì sao branch selector có thể bỏ sót một consumer version đang triển khai.
- Kiểm tra branch/version/deployment records được publish vào Broker.
- Thiết kế selector kết hợp cho pull request, main branch và release pipeline.
- Chẩn đoán khác biệt giữa “pact không được chọn”, “verification chưa có” và “can-i-deploy bị từ chối”.
- Phân biệt Pact Broker selectors với cách Spring Cloud Contract chọn contract source.

## 1. Selector quyết định phạm vi verification

Pact Broker lưu pact theo participant và version. Một consumer có thể publish pact từ nhiều branch hoặc nhiều release; provider có thể có nhiều version đang được triển khai. Provider verification cần biết **những pact nào phải được replay với provider build hiện tại**.

~~~mermaid
flowchart TD
  C["Consumer test tạo pact"] --> P["Publish pact + consumer version"]
  P --> B["Pact Broker"]
  D["Deployment/release event"] --> B
  V["Provider build + version/branch"] --> S["Consumer version selectors"]
  B --> S
  S --> L["Danh sách pact được chọn"]
  L --> R["Provider verification"]
  R --> Q["Publish verification result"]
  Q --> M["Compatibility matrix"]
  M --> G["can-i-deploy"]
~~~

Selector có ảnh hưởng trực tiếp tới danh sách pact trong bước provider verification. Nó không thay đổi nội dung pact, không sửa provider implementation và không chứng minh những pact không được chọn là tương thích.

Ví dụ provider verification chỉ chọn `mainBranch = true`. Nếu `checkout-service` đang chạy trong production bằng version được publish từ branch `release/2.x`, pact của release branch có thể không nằm trong tập được xác minh. Provider test vẫn xanh nếu pact từ main branch pass.

**Điểm cần nhớ:** kết quả “tất cả pact được tải về đều pass” khác với “tất cả consumer versions đang triển khai đều đã được xác minh”.

## 2. Phân biệt bốn khái niệm: version, branch, environment và selector

Những giá trị này thường bị nhập làm một:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Participant | `checkout-service` | Tên consumer/provider trong Broker |
| Participant version | Commit SHA `a84f...` | Định danh bất biến cho một build |
| Branch | `release/2.x` | Nhóm các version được phát triển trên cùng nhánh |
| Environment | `production` | Nơi một version đã được ghi nhận là deployed |
| Selector | `deployedOrReleased`, `matchingBranch` | Quy tắc chọn participant versions/pacts |
| Verification result | Consumer version + provider version + pass/fail | Bằng chứng cho một cặp version |

Một commit SHA không phải branch. Branch không phải environment. `production` không phải tag thay thế cho version. Selector là quy tắc truy vấn metadata đó.

### 2.1. Participant version nên bất biến

Mỗi build nên có version có thể truy nguyên, thường là full commit SHA hoặc một build identifier duy nhất gắn với commit. Không publish nhiều nội dung pact khác nhau dưới cùng một version string mutable.

Nếu consumer publish pact với version `checkout-1.8-SNAPSHOT` cho nhiều build khác nhau, Broker khó phân biệt chính xác artifact nào được deploy. Một selector có thể chọn version mà nhóm nghĩ là mới nhất nhưng nội dung đã bị ghi đè.

### 2.2. Branch phải được publish cùng version

Khi publish pact, consumer cần cung cấp branch metadata tương ứng với commit đã tạo pact. Provider verification cũng cần biết provider version và provider branch để những selector như `matchingBranch` có ngữ cảnh so khớp.

Nếu branch metadata bị thiếu hoặc sai, selector branch-based không thể suy ra nhánh đúng chỉ từ tên artifact hay Git checkout cục bộ.

## 3. Các selector thường gặp trong Pact Broker

Pact Broker hỗ trợ nhiều cách chọn consumer versions. Tên thuộc tính và cách cấu hình cụ thể phụ thuộc Pact Broker/Pact JVM version, nhưng ý nghĩa phổ biến như sau:

| Selector | Ý nghĩa | Dùng khi |
|---|---|---|
| `branch` | Chọn version từ một branch được chỉ định | Xác minh một release branch cụ thể |
| `mainBranch` | Chọn version thuộc main branch đã cấu hình cho participant | Bảo vệ dòng phát triển chính |
| `matchingBranch` | Chọn consumer branch khớp provider branch | Kiểm tra các nhánh làm việc song song |
| `deployed` | Chọn version đã được ghi nhận đang deployed | Bảo vệ các consumer versions đã triển khai |
| `released` | Chọn version đã được ghi nhận released | Bảo vệ các version được phát hành theo quy trình |
| `deployedOrReleased` | Chọn các version thuộc nhóm deployed hoặc released | Bao phủ các version đã đưa vào sử dụng |
| `environment` | Chọn version được ghi nhận deployed trong environment cụ thể | Kiểm tra consumer đang chạy ở production/staging |
| `tag` | Chọn version có tag tương ứng | Tương thích quy trình cũ dùng tags |

Không nên chọn selector chỉ vì tên có vẻ gần với môi trường mong muốn. Hãy xác định chính xác câu hỏi:

- Muốn kiểm tra pact từ nhánh đang phát triển? Chọn branch/matching branch.
- Muốn kiểm tra main branch? Chọn mainBranch.
- Muốn bảo vệ consumer đang chạy production? Chọn environment hoặc deployed selector phù hợp.
- Muốn bao phủ mọi version đang deployed/released? Chọn deployedOrReleased theo chính sách.

### 3.1. branch là phép chọn cụ thể, không phải chọn mọi nhánh

Selector `branch = "main"` chỉ nhắm tới branch `main`. Nó không tự bao gồm `release/2.x`, `hotfix/2.4` hoặc một branch production khác.

Tương tự, selector `branch = "release/2.x"` không bảo vệ main branch. Nếu pipeline cần nhiều dòng phát triển, khai báo tập selector có chủ đích hoặc dùng selector deployment-based.

### 3.2. mainBranch phụ thuộc metadata main branch trong Broker

`mainBranch` có nghĩa là main branch được Broker nhận diện cho participant. Đừng mặc định Broker luôn biết branch nào là main chỉ vì repository Git có branch `main`. Kiểm tra cấu hình participant/main branch trong Broker và branch metadata đã publish.

Một repository dùng `trunk`, `develop` hoặc `master` có thể có main branch khác `main`. Nếu Broker nhận diện sai, selector có thể chọn nhầm version hoặc không trả về version nào.

### 3.3. matchingBranch cần provider branch

`matchingBranch` hữu ích khi provider và consumer cùng sử dụng branch name tương ứng, ví dụ provider branch `feature/order-v2` và consumer branch `feature/order-v2`.

Để selector có thể so khớp, provider verification cần publish metadata branch của provider version. Nếu provider branch không được truyền hoặc branch naming giữa các repository không thống nhất, kết quả selection có thể rỗng hoặc không đúng kỳ vọng.

Không suy ra provider branch từ consumer branch. Hai participant có metadata độc lập.

### 3.4. deployedOrReleased không tự biết hệ thống đang chạy version nào

Selector này dựa vào deployment/release records đã được ghi trong Pact Broker. Nếu pipeline deploy nhưng không gọi Broker để record deployment, Broker không có đủ dữ liệu để chọn version đó theo trạng thái deployed.

Đây là nguyên nhân phổ biến của “pact production bị bỏ sót”: ứng dụng thực tế đang chạy nhưng Broker không được cập nhật deployment record.

### 3.5. environment cần tên environment nhất quán

Selector environment chỉ hữu ích khi deployment được record vào đúng tên môi trường. `prod`, `production`, `prod-eu` và `production-eu` có thể là các tên khác nhau trong Broker.

Nếu deployment pipeline record `production-eu` nhưng provider selector truy vấn `production`, kết quả không nhất thiết bao gồm version đã triển khai ở `production-eu`. Chuẩn hóa tên environment trên mọi repository và pipeline.

## 4. Nhiều selector thường tạo tập hợp hợp nhất

Khi cấu hình nhiều consumer version selectors, mục tiêu thường là chọn pact phù hợp với **bất kỳ** quy tắc nào trong danh sách. Ví dụ kết hợp:

- Consumer main branch.
- Consumer branch khớp provider branch.
- Consumer versions đang deployed hoặc released.

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
~~~

Đây là ví dụ Pact JVM JUnit 5 minh họa. Tên annotation/thuộc tính cần đối chiếu version đang pin trong dự án.

Tư duy quan trọng là **hợp của các tập được chọn**, không phải phép giao bắt buộc một version đồng thời nằm trên main branch, matching branch và deployed. Tuy nhiên, hãy kiểm tra Pact Broker/Pact JVM version và danh sách pact thực tế trong log; đừng suy đoán semantics từ annotation đã compile.

### 4.1. Vì sao union selector hữu ích?

Giả sử provider branch là `main`:

| Consumer version | Branch | Deployment | Main selector | Matching branch | Deployed/released |
|---|---|---|---:|---:|---:|
| `c101` | `main` | Không | Có | Có | Không |
| `c202` | `feature/new-tax` | Không | Không | Không | Không |
| `c303` | `release/2.x` | Production | Không | Không | Có |
| `c404` | `hotfix/2.4` | Production | Không | Không | Có |

Nếu chỉ dùng mainBranch, `c303` và `c404` bị bỏ sót. Kết hợp deployedOrReleased giúp bao phủ versions đã đưa vào sử dụng mà không cần liệt kê thủ công từng release branch.

### 4.2. Selector rộng có thể tăng chi phí và nhiễu

Một selector `latest` hoặc branch wildcard quá rộng có thể chọn pact từ nhánh thử nghiệm không liên quan tới provider build. Điều này làm verification chậm, tạo failure không có ý nghĩa đối với release và khiến nhóm khó nhận ra pact production bị thiếu.

Mục tiêu không phải chọn càng nhiều càng tốt; mục tiêu là chọn **đủ các consumer versions có liên quan tới quyết định hiện tại**.

## 5. Tình huống điển hình: production chạy release branch nhưng provider chỉ verify main

Giả sử:

- `checkout-service` version `c303` được build từ `release/2.x`.
- `c303` đã deployed vào `production`.
- `order-service` chuẩn bị release provider version `p510`.
- Provider verification chỉ dùng `@VersionSelector(mainBranch = true)`.

Luồng có thể xảy ra:

1. Broker trả pact từ `checkout-service` main branch.
2. Provider verifier chạy pact đó với `order-service` p510.
3. Verification pass.
4. Pipeline ghi nhận provider verification thành công.
5. Release team tưởng provider đã kiểm tra với consumer đang chạy production.
6. Nhưng pact từ checkout `c303` trên release branch chưa được chọn.

Nếu `release/2.x` có interaction cũ mà main đã bỏ, provider p510 có thể phá consumer production dù verification job xanh.

**Cách khắc phục:** thêm selector deployed/deployedOrReleased hoặc environment phù hợp; bảo đảm deployment records của checkout `c303` đã được ghi; chạy lại provider verification và kiểm tra pact version thực tế trong report.

## 6. Tình huống ngược lại: branch selector chọn pact thử nghiệm chưa được deploy

Provider branch `feature/new-order` dùng `matchingBranch = true`. Consumer cũng có branch `feature/new-order` và publish pact thử nghiệm. Pact đó được chọn để provider verification.

Điều này hữu ích cho feedback nhanh trong pull request, nhưng nó không có nghĩa pact đó là hợp đồng đang chạy production. Nếu test release pipeline dùng matchingBranch như nguồn selection duy nhất, nó có thể xác minh branch thử nghiệm và bỏ sót consumer versions deployed trên các release branches khác.

Tách mục đích:

- **Pull request:** kiểm tra pact từ branch liên quan để feedback nhanh.
- **Main build:** kiểm tra main branch và các version đã triển khai.
- **Release/deploy gate:** kiểm tra consumer versions đang deployed trong target environment.

Không dùng một selector profile cho mọi pipeline chỉ vì dễ chia sẻ cấu hình.

## 7. Publish branch metadata đúng cách

Pact Broker cần biết pact version được tạo từ branch nào. Khi publish pact, cung cấp:

- Consumer participant name.
- Consumer version bất biến, thường là commit SHA.
- Consumer branch name.
- Pact content tương ứng với chính commit đó.

Provider verification cần cung cấp:

- Provider participant name.
- Provider version bất biến.
- Provider branch name.
- Kết quả verification gắn với provider version và pact version đã verify.

Một ví dụ metadata khái niệm:

~~~text
consumer: checkout-service
consumerVersion: 4f12a9d...
consumerBranch: release/2.x

provider: order-service
providerVersion: 8b77c10...
providerBranch: main
~~~

Pact JVM có các property/provider configuration để truyền version và branch, chẳng hạn `pact.provider.version` và `pact.provider.branch`; cách truyền qua system properties, Gradle/Maven plugin hoặc CI environment phụ thuộc integration. Hãy kiểm tra logs để xác nhận giá trị thực sự được publish.

### 7.1. Không dùng tên branch làm participant version

Nếu dùng `main` làm version cho mọi pact trên main branch, nhiều build khác nhau có thể ghi đè cùng participant version. Version phải định danh build; branch là metadata phân nhóm.

Tương tự, không dùng `production` làm version. `production` là environment nơi một version đã được deploy, không phải nội dung build.

### 7.2. Branch rename cần cập nhật Broker và pipeline

Nếu repository đổi `master` thành `main`, hoặc `release/2.x` thành `release/3.x`, cập nhật:

- Pipeline publish pact branch metadata.
- Provider verification branch metadata.
- Broker participant main branch setting nếu cần.
- Selector branch cố định.
- Deployment records/environment mapping.
- Quy trình rollback/undeploy nếu version cũ vẫn chạy.

Một branch rename không tự di chuyển metadata cũ trong Broker. Xác minh branch records trước khi xóa selector cũ.

## 8. Deployment records: điều kiện để selector thấy hợp đồng đã triển khai

Selector deployment-based chỉ đáng tin nếu pipeline ghi nhận vòng đời deployment.

Các thao tác Broker thường gặp:

| Sự kiện | Ý nghĩa |
|---|---|
| Record deployment | Ghi participant version được deploy vào environment |
| Record undeployment | Ghi nhận version đã rời environment |
| Record release | Ghi version đã được release theo workflow release |
| Query deployed versions | Xem version hiện được ghi nhận đang chạy |
| Query environment | Kiểm tra những participant/version được ghi trong environment |

Ví dụ lệnh minh họa cho deployment:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version <consumer-commit-sha> \
  --environment production
~~~

Khi version rời môi trường, pipeline cần record undeployment tương ứng theo cú pháp Broker CLI version đang dùng. Nếu chỉ record deploy mà không record undeploy, Broker có thể tiếp tục coi version cũ là đang deployed, khiến selector chọn thêm pact không còn đại diện runtime hiện tại.

### 8.1. Record đúng thời điểm

Record deployment sau khi deployment thực sự thành công, không phải ngay khi bắt đầu pipeline. Nếu record trước rồi deploy fail, Broker sẽ cho rằng version đang chạy dù thực tế chưa được đưa lên môi trường.

Với blue/green hoặc canary:

- Ghi rõ version thực sự nhận traffic.
- Nếu hai version cùng nhận traffic, policy cần đại diện cả hai.
- Chỉ record undeploy version cũ sau khi traffic đã rời nó.
- Không ghi deployment vào production chỉ vì artifact đã publish.

### 8.2. Mỗi participant cần record riêng

Một release có thể deploy `checkout-service` nhưng chưa deploy `order-service`. Record deployment cho một participant không tự record các participant khác. Pipeline cần phát deployment event cho đúng participant/version.

## 9. environment selector và deployedOrReleased khác nhau thế nào?

| Câu hỏi | environment | deployedOrReleased |
|---|---|---|
| Phạm vi | Environment được chỉ định | Các version được ghi nhận deployed hoặc released theo selector |
| Dùng để | Bảo vệ một môi trường cụ thể | Bao phủ versions đang được sử dụng/phát hành theo policy |
| Cần deployment record | Có | Cần deployment/release records tương ứng |
| Dễ bỏ sót | Version ở environment khác | Version không được record deployed/released |
| Rủi ro | Sai tên environment | Release record stale hoặc thiếu undeploy |

Nếu quyết định là “provider build mới phải tương thích với mọi consumer đang chạy production”, selector environment production có thể thể hiện ý định rõ. Nếu tổ chức cần bao phủ nhiều môi trường hoặc versions released ngoài deployment hiện tại, deployedOrReleased có thể phù hợp hơn.

Không mặc định selector environment sẽ bao gồm mọi version từng chạy trong environment. Broker thường phản ánh trạng thái deployment đã record, không phải lịch sử vô hạn. Nếu cần lịch sử, truy vấn deployment history hoặc policy riêng.

## 10. Tag cũ và branch selectors

Một số workflow cũ dùng Pact tags như `prod`, `test`, `master`. Branch-aware workflow thường rõ ràng hơn vì branch biểu diễn nguồn phát triển và có thể được dùng để liên kết verification với nhánh.

Tags có thể gây vấn đề:

- Một version có thể mang tag không còn đúng trạng thái hiện tại.
- Nhóm quên gỡ tag cũ.
- Tag `prod` được dùng như môi trường nhưng deployment records không được cập nhật.
- Nhiều branch cùng publish tag chung làm selection khó hiểu.
- Branch rename không được phản ánh rõ qua tag.

Nếu hệ thống còn dùng tags, hãy ghi rõ ý nghĩa và owner. Không chuyển toàn bộ selector từ tag sang branch một cách đột ngột khi Broker còn metadata cũ; thực hiện migration có kiểm soát, so sánh pact được chọn ở cả hai cơ chế và sau đó bỏ selector legacy.

## 11. Fallback selector không thay thế deployment selector

Một số cấu hình hỗ trợ fallback branch/tag khi branch cụ thể chưa có pact. Fallback hữu ích để branch mới có thể nhận contract baseline trong lúc consumer chưa publish pact trên branch đó.

Tuy nhiên:

- Fallback không tự tạo deployment record.
- Fallback branch không đảm bảo chọn đúng release đang chạy production.
- Fallback tag có thể trỏ tới version cũ.
- Nếu nhánh được yêu cầu có pact nhưng nội dung stale, fallback không sửa được stale metadata.
- Fallback có thể che việc consumer chưa publish pact từ branch mới.

Hãy xác định fallback dùng để giải quyết tình huống nào và ghi rõ trong pipeline. Không dùng fallback như cách thay thế cho `deployedOrReleased` hoặc environment selector.

## 12. Selector và can-i-deploy giải quyết hai câu hỏi khác nhau

Đây là nguồn nhầm lẫn lớn.

**Provider verification selectors** trả lời: “Provider build này sẽ tải và verify những consumer pacts nào?”

**can-i-deploy** trả lời: “Version participant này có tương thích với các participant versions liên quan tới môi trường triển khai đích, dựa trên pact và verification results trong Broker hay không?”

~~~mermaid
flowchart TD
  A["Provider build"] --> B["Selectors chọn pacts"]
  B --> C["Run provider verification"]
  C --> D["Publish verification results"]
  D --> E["Pact Broker compatibility matrix"]
  F["Deployment records"] --> E
  E --> G["can-i-deploy"]
  G --> H["Allow / deny deployment"]
~~~

Nếu provider verification selector bỏ sót pact production, không có verification result mới cho cặp provider/consumer version đó. `can-i-deploy` có thể từ chối hoặc báo thiếu bằng chứng tùy trạng thái matrix/policy; nó không tự chạy lại provider test.

### 12.1. Ví dụ can-i-deploy

Lệnh minh họa:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version <provider-commit-sha> \
  --to-environment production
~~~

Lệnh này cần Broker có deployment records và verification results phù hợp. Nếu `checkout-service` production version chưa được record, Broker không thể đánh giá đúng trạng thái triển khai thực tế chỉ dựa vào tên environment.

### 12.2. Không thay can-i-deploy bằng kiểm tra build xanh

Provider verification pass với pact được chọn không đủ để quyết định deploy. Deployment gate cần kiểm tra compatibility với versions đang triển khai tại target environment.

Ngược lại, `can-i-deploy` pass cũng không có nghĩa mọi branch feature đều đã được verify; nó trả lời câu hỏi compatibility theo tập versions liên quan đến deployment target.

## 13. Cấu hình provider verification trong Pact JVM

Một cấu hình annotation minh họa:

~~~java
@Provider("order-service")
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
@ExtendWith(PactVerificationInvocationContextProvider.class)
class OrderProviderPactTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là skeleton minh họa Pact JVM JUnit 5. Imports, annotation members và cách cấu hình target cần đối chiếu Pact JVM version. Mục tiêu của selectors trong ví dụ là bao gồm pact từ main branch, pact từ consumer branch khớp provider branch và pact từ consumer versions đã deployed hoặc released.

### 13.1. Truyền provider version và branch

Provider verification result cần gắn với version/branch chính xác. Trong Pact JVM, cấu hình thường dùng các property như:

~~~text
pact.provider.version=<immutable-provider-commit>
pact.provider.branch=<provider-git-branch>
~~~

Có thể truyền qua JVM system properties, build plugin hoặc CI environment theo integration. Không để giá trị mặc định `local` hoặc tên branch chung chung trong release pipeline nếu Broker cần phân biệt provider builds.

Nếu provider branch không được publish, `matchingBranch` không thể thực hiện mục đích so khớp branch như mong đợi.

### 13.2. Đọc log selection, không chỉ đọc summary pass/fail

Provider verification log nên giúp trả lời:

- Broker URL và provider participant nào được dùng?
- Consumer version selectors nào được cấu hình?
- Consumer pacts nào đã được resolve?
- Pact version và branch nào được chọn?
- Pact nào pending hoặc bị bỏ qua theo policy?
- Provider version/branch nào gắn với verification result?
- Verification result đã publish thành công chưa?

Nếu log chỉ cho thấy `BUILD SUCCESS`, hãy bật/report chi tiết phù hợp để thấy pact selection. Một job không tìm thấy pact có thể pass vì không có test nào để chạy.

## 14. Pending pacts không đồng nghĩa pact bị bỏ sót

Pact Broker/Pact JVM có thể hỗ trợ pending pacts để một pact mới hoặc chưa được verify không làm provider build thất bại theo cùng cách với pact đã biết. Đây là **chính sách xử lý kết quả verification**, khác với selector.

Phân biệt:

- **Không được chọn:** pact không nằm trong tập Broker trả về theo selectors.
- **Được chọn nhưng pending:** pact được tải nhưng được xử lý theo pending policy.
- **Được chọn và fail:** provider không đáp ứng interaction.
- **Được chọn và pass:** provider verification thành công.
- **Được chọn nhưng không verify/publish được:** lỗi test execution hoặc Broker publication.

Pending không phải cơ chế thay thế cho deployment selectors. Nếu pact production không được chọn, bật/tắt pending không làm nó xuất hiện.

## 15. Những nguyên nhân phổ biến khiến selector bỏ sót pact

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Pact production không xuất hiện | Chỉ chọn mainBranch | So sánh deployed versions với selector config |
| matchingBranch trả rỗng | Thiếu provider branch metadata | Provider version/branch trong verification logs |
| mainBranch không chọn đúng | Broker main branch setting sai | Participant main branch configuration |
| Environment selector không thấy version | Tên environment khác | Deployment record và environment spelling |
| deployedOrReleased không có pact | Chưa record deploy/release | Broker deployment/release records |
| Release branch bị bỏ qua | Chỉ chọn branch main | Thêm deployment-based selector hoặc branch release |
| Pact cũ vẫn được chọn | Chưa record undeployment | Deployment history và cleanup events |
| Pact feature branch xuất hiện trong release job | Selector matchingBranch/latest quá rộng so với policy | Branch metadata và mục tiêu pipeline |
| Pact có tag nhưng không được chọn | Selector branch không đọc tag | Pact version metadata và selector type |
| Broker trả pact nhưng test không chạy | Pending/ignore/verification configuration | Test invocation report |
| Test chạy nhưng result không có trong matrix | Publish verification result fail hoặc provider version sai | Broker publication logs |
| can-i-deploy báo thiếu verification | Pact không được verify hoặc version pair chưa có result | Compatibility matrix |
| can-i-deploy dùng consumer cũ | Deployment record stale | Record undeployment và deployment version mới |
| Một consumer mất khỏi Broker query | Consumer name filter hoặc selector giới hạn | Consumer participant filter |

## 16. Quy trình chẩn đoán khi production pact bị bỏ sót

Thực hiện theo thứ tự để không sửa selector dựa trên phỏng đoán.

### Bước 1: Xác định version thực tế đang chạy

Lấy immutable version/commit của consumer từ deployment manifest, image label hoặc release record. Không dùng branch name thay cho version.

### Bước 2: Kiểm tra deployment record trong Broker

Xác nhận đúng participant, version và environment. Nếu version đang chạy nhưng Broker không có record, sửa pipeline deployment recording trước.

### Bước 3: Kiểm tra pact version metadata

Mở pact/version tương ứng và xác nhận branch được publish đúng. Một pact content đúng nhưng branch metadata sai vẫn có thể bị branch selector bỏ qua.

### Bước 4: Đọc provider selector configuration

Liệt kê mọi selector và trả lời selector nào được kỳ vọng chọn version đó. Nếu chỉ có mainBranch, không mong đợi release branch được bao phủ.

### Bước 5: Đối chiếu provider branch

Nếu dùng matchingBranch, xác nhận provider version đang verify được gắn với branch đúng và tên branch có thể khớp consumer branch.

### Bước 6: Xem danh sách pact thực tế đã resolve

Dựa trên provider verification logs hoặc Broker query. Đối chiếu consumer name, consumer version, branch và pact content. Không suy ra selection chỉ từ cấu hình source.

### Bước 7: Chạy lại provider verification

Sau khi sửa metadata hoặc selector, chạy verification trên provider build/version dự kiến và xác nhận pact production đã được replay.

### Bước 8: Xác nhận verification result được publish

Một test pass cục bộ không đủ. Broker cần result gắn với đúng provider version và consumer pact version.

### Bước 9: Chạy can-i-deploy cho environment đích

Dùng target environment thực tế và version provider sẽ triển khai. Nếu gate còn báo thiếu evidence, kiểm tra matrix và deployment records, không bỏ qua gate chỉ để pipeline xanh.

## 17. Selector profile theo loại pipeline

Một policy thực tế thường có nhiều profile.

| Pipeline | Mục tiêu | Selector profile gợi ý |
|---|---|---|
| Consumer pull request | Feedback cho thay đổi consumer | Consumer branch tương ứng và baseline cần thiết |
| Provider pull request | Kiểm tra branch provider đang phát triển | mainBranch + matchingBranch, tùy policy |
| Provider main build | Bảo vệ main và consumer đang sử dụng | mainBranch + deployedOrReleased |
| Release candidate | Bảo vệ các consumer đang ở target environment | environment selector + các version cần bao phủ |
| Production deployment gate | Kiểm tra compatibility với participant versions đang chạy production | can-i-deploy tới environment production |
| Hotfix branch | Bảo vệ consumer deployed và release branch liên quan | Matching branch + deployed/environment selectors |

Các profile trên là mẫu định hướng. Một tổ chức có thể cần thêm selectors cho release branches, hoặc tách job nhanh và job đầy đủ. Quan trọng là policy phải nói rõ pact nào cần được verify trước mỗi quyết định.

### 17.1. Không dùng cùng một cấu hình cho mọi mục tiêu

Một pull request cần phản hồi nhanh, trong khi release pipeline cần bảo vệ consumer đang chạy. Nếu selector release quá hẹp, production pact bị bỏ sót. Nếu selector pull request quá rộng, build chậm và feedback khó hiểu.

Có thể dùng hai job:

- **Fast verification:** main/matching branch.
- **Compatibility verification:** deployed/released hoặc environment selector.

Release gate chỉ pass khi job compatibility có evidence đầy đủ.

## 18. Spring Cloud Contract có selector riêng, không dùng Pact Broker selectors

Trong module này có cả Pact và Spring Cloud Contract, nên cần tránh nhầm cơ chế.

**Pact Broker consumer version selectors** chọn Pact versions theo participant metadata như branch, deployment và release records.

**Spring Cloud Contract** thường lấy contract source từ thư mục, repository hoặc artifact được cấu hình cho plugin. Việc chọn source branch/revision phụ thuộc cách dự án cấu hình contract repository và build plugin; nó không tự dùng `@VersionSelector` của Pact JVM.

| Cơ chế | Nguồn được chọn |
|---|---|
| Pact Broker matchingBranch | Consumer pact versions có branch khớp provider branch |
| Pact Broker deployedOrReleased | Pact versions có deployment/release records |
| SCC contractsDirectory | Contract files trong thư mục được cấu hình |
| SCC contract Git repository/branch config | Contract source revision/branch theo cấu hình SCC plugin |
| Stub Runner Maven coordinates | Stubs artifact theo group/artifact/version/classifier |

Nếu pipeline chạy cả SCC và Pact, lưu log selection riêng. Một SCC contract không xuất hiện do contractsDirectory sai không được chữa bằng cách thêm Pact Broker selector; ngược lại, pact production bị bỏ sót không được chữa bằng cách thay SCC contract folder.

## 19. Tránh selector rộng nhưng không có kiểm soát

Selector rộng có thể làm provider verify pact từ các branch đã bỏ, test experiments hoặc version không còn liên quan. Một policy tốt cần:

- Định nghĩa branch chính của từng participant.
- Dùng branch metadata nhất quán.
- Record deployment/undeployment tự động.
- Chỉ chọn consumer versions có liên quan tới mục tiêu pipeline.
- Có báo cáo danh sách pact được chọn.
- Cảnh báo khi số pact bằng 0 ngoài trường hợp dự kiến.
- Cảnh báo khi consumer deployed không có pact/version metadata.
- Không dùng mutable latest làm release evidence duy nhất.
- Theo dõi selectors legacy dựa trên tags và loại bỏ có kế hoạch.

### 19.1. Kiểm tra số lượng pact được chọn

Một pipeline có thể ghi nhận:

~~~text
provider: order-service
providerVersion: 8b77c10...
providerBranch: main
selectionProfile: release-compatibility
selectedConsumers:
  - checkout-service
  - inventory-service
selectedPacts: 7
deployedConsumerVersions:
  - checkout-service / 4f12a9d... / production
  - inventory-service / 19ca2b1... / production
verifiedInteractions: 7
failedInteractions: 0
publishedResults: 7
~~~

Các con số là ví dụ. CI nên so sánh consumer deployed versions với danh sách pact đã resolve; nếu một participant đang deployed nhưng không có pact được chọn, cần cảnh báo hoặc fail theo policy.

## 20. Rollback, canary và nhiều version cùng tồn tại

Một environment có thể tạm thời chạy nhiều version:

- Blue/green deployment đang chuyển traffic.
- Canary chỉ nhận một phần traffic.
- Rollback giữ version trước hoạt động.
- Region A và region B deploy khác commit.
- Consumer cũ vẫn chạy trong một số worker.

Nếu Broker chỉ record version mới quá sớm, selector có thể bỏ sót version cũ vẫn nhận traffic. Nếu record undeployment quá sớm, Broker có thể đánh giá sai trạng thái thực.

Chính sách phải xác định **version nào đang thực sự phục vụ traffic** và record mọi version liên quan. Với nhiều region, có thể dùng environment tách biệt theo region hoặc quy ước deployment phù hợp; tránh ghi tất cả thành production nếu cần phân biệt trạng thái.

### 20.1. Rollback là một deployment event mới

Khi rollback về version cũ, ghi nhận version đó đang deployed lại theo quy trình Broker phù hợp. Không chỉ sửa deployment record của version mới mà bỏ quên version rollback. Provider verification cần kiểm tra consumer pact của version thực sự đang chạy sau rollback.

## 21. Ví dụ end-to-end: sửa selector bị thiếu release branch

Tình trạng ban đầu:

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true)
    }
)
~~~

Provider verification chỉ chọn consumer main branch.

Deployment records:

~~~text
checkout-service:
  version: 4f12a9d
  branch: release/2.x
  environment: production

inventory-service:
  version: 19ca2b1
  branch: main
  environment: production
~~~

Provider `order-service` chuẩn bị release từ main. Pact từ checkout release branch có interaction cũ `/v1/orders/{id}`; pact main branch đã chuyển sang `/v2/orders/{id}`.

Cấu hình rộng hơn theo mục tiêu:

~~~java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(matchingBranch = true),
        @VersionSelector(deployedOrReleased = true)
    }
)
~~~

Sau khi sửa:

1. Xác nhận checkout `4f12a9d` đã được record deployed production.
2. Xác nhận pact version có branch `release/2.x`.
3. Chạy provider verification với provider version và branch chính xác.
4. Xác nhận checkout pact xuất hiện trong danh sách được resolve.
5. Nếu provider không còn hỗ trợ `/v1`, verification sẽ fail và chỉ ra breaking change.
6. Nếu provider hỗ trợ cả `/v1` và `/v2`, verification cần pass với cả pact versions đã chọn.
7. Publish verification results lên Broker.
8. Chạy `can-i-deploy` tới production trước khi deploy.

Kết quả có ý nghĩa vì pipeline đã kiểm tra consumer đang triển khai, không chỉ consumer main branch.

## 22. Checklist review selector

### Metadata
- [ ] Consumer pact version là immutable build/commit identifier.
- [ ] Consumer branch metadata được publish đúng.
- [ ] Provider version và provider branch được truyền khi verify.
- [ ] Broker participant main branch được cấu hình đúng.
- [ ] Deployment/release records phản ánh trạng thái thực.
- [ ] Environment names thống nhất trên các pipeline.

### Selector
- [ ] Selector phù hợp mục tiêu pipeline.
- [ ] mainBranch không bị nhầm với mọi release branch.
- [ ] matchingBranch có provider branch metadata.
- [ ] deployed/deployedOrReleased được dùng khi cần bảo vệ consumer đang chạy.
- [ ] environment selector trỏ đúng environment.
- [ ] Branch selector exact không bỏ sót release/hotfix branch liên quan.
- [ ] Tag legacy có policy migration rõ.
- [ ] Fallback không che việc thiếu pact hoặc deployment record.
- [ ] Log cho thấy danh sách pact thực tế được chọn.

### Verification và deployment gate
- [ ] Số pact được chọn không bằng 0 ngoài trường hợp dự kiến.
- [ ] Consumer deployed versions được đối chiếu với selected pact versions.
- [ ] Provider verification thực sự chạy cho các pact đã chọn.
- [ ] Verification results được publish với đúng provider version.
- [ ] Pending pact policy không bị nhầm với selector coverage.
- [ ] can-i-deploy kiểm tra đúng target environment.
- [ ] Rollback/canary/multi-region records được xử lý.
- [ ] Pact Broker selectors và SCC contract source selection được cấu hình riêng.

## 23. Tài liệu tham khảo theo phiên bản

- [Pact Broker — Consumer version selectors](https://docs.pact.io/pact_broker/advanced_topics/consumer_version_selectors)
- [Pact Broker — Recording deployments](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact JVM — JUnit 5 provider verification](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Branches](https://docs.pact.io/pact_broker/branches)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)

Pact Broker selector capabilities và Pact JVM annotation members có thể thay đổi theo version. Khi áp dụng, kiểm tra tài liệu đúng Broker/JVM release, provider verification log và danh sách pact đã resolve. Không kết luận selection đúng chỉ vì annotation compile hoặc build exit code bằng 0.

---

**Kết luận:** Selector chỉ hữu ích khi metadata version, branch và deployment được publish chính xác. `mainBranch` bảo vệ main branch, `matchingBranch` hỗ trợ branch tương ứng, còn `deployedOrReleased` hoặc `environment` giúp bao phủ các consumer versions đã đưa vào sử dụng. Hãy kiểm tra danh sách pact thực tế được resolve, xác minh provider và publish result trước khi dùng `can-i-deploy` làm deployment gate. Khi tách rõ selector coverage, verification evidence và deployment records, nhóm Java/Spring tránh được tình huống provider build xanh nhưng vô tình bỏ qua hợp đồng của consumer đang chạy production.

