# Phân biệt deployment và release có nhiều phiên bản còn được hỗ trợ

## 1. Mục tiêu và vấn đề cần giải quyết

Trong hệ thống Java/Spring có nhiều microservice, một dịch vụ có thể chạy nhiều phiên bản cùng lúc. Khi triển khai kiểu rolling hoặc canary, instance cũ và mới cùng nhận traffic trong một khoảng thời gian. Với ứng dụng di động, desktop agent hoặc đối tác bên ngoài, một phiên bản consumer đã được phát hành có thể tiếp tục được sử dụng trong nhiều tháng dù backend đã triển khai bản mới. Vì vậy, câu hỏi **“bản mới đã deploy chưa?”** không đủ để xác định **“những phiên bản nào vẫn cần được hỗ trợ?”**.

Trong quản lý contract testing, cần phân biệt:

- **Deployment:** một phiên bản ứng dụng được đưa vào chạy trong một môi trường cụ thể, ví dụ checkout-service 4.8.1 đang chạy ở production.
- **Release:** một phiên bản được phát hành hoặc cho phép sử dụng theo quy trình sản phẩm, ví dụ mobile app 4.9.0 đã được phát hành cho người dùng, dù không có một backend deployment tương ứng.
- **Supported version:** phiên bản mà tổ chức vẫn cam kết tương thích hoặc cần giữ hoạt động theo chính sách sản phẩm/vận hành.

Ba khái niệm này liên quan nhưng không đồng nghĩa. Một version có thể đã release nhưng chưa được mọi người dùng cập nhật; một version đã deploy có thể đang ở canary; một version cũ có thể vẫn được hỗ trợ vì khách hàng chưa nâng cấp. **Pact Broker cần được cập nhật đúng dữ liệu deployment/release để can-i-deploy và consumer version selectors đánh giá được phạm vi tương thích thực tế.**

Bài thuộc chương **Triển khai tương thích** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, bao gồm consumer interaction, provider verification, quản lý phiên bản, cô lập dữ liệu, phát hiện breaking change và CI/CD. Bài này tập trung vào việc **phân biệt deployment và release khi nhiều phiên bản còn được hỗ trợ**, rồi đưa sự khác biệt đó vào chính sách tương thích.

Sau bài học, bạn có thể:

1. Phân biệt application version, deployment, release và supported version.
2. Giải thích vì sao nhiều consumer versions có thể cùng hoạt động hoặc còn được hỗ trợ.
3. Ghi nhận deployment/release đúng thời điểm trong Pact Broker.
4. Dùng Pact verification và can-i-deploy để bảo vệ các version liên quan trước khi triển khai provider.
5. Thiết kế rollout, rollback và deprecation khi provider cần thay đổi contract.
6. Nhận diện dữ liệu lifecycle sai khiến CI xanh giả hoặc chặn deploy không cần thiết.
7. Xây dựng quy trình CI/CD có version và environment rõ ràng cho Java/Spring services.

## 2. Bốn khái niệm không được dùng thay thế nhau

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Application version** | Đang nói tới build/commit/release nào của ứng dụng? | checkout-service 4.8.1 hoặc commit a13f... |
| **Deployment** | Version nào đã được đưa vào chạy ở môi trường nào? | inventory-service 7.2.0 được deploy vào production. |
| **Release** | Version nào đã được phát hành/cho phép sử dụng? | Android app 4.9.0 đã được phát hành cho người dùng. |
| **Supported version** | Version nào vẫn thuộc phạm vi tương thích mà nhóm cam kết? | Mobile 4.6, 4.7, 4.8 vẫn được backend hỗ trợ. |

**Deployment là một sự kiện gắn với môi trường.** Một version có thể được deploy ở staging, sau đó production; hoặc được triển khai theo canary rồi mới thay thế hoàn toàn instance cũ.

**Release là trạng thái phát hành theo vòng đời sản phẩm.** Trong nhiều hệ thống, release không đồng nghĩa với việc deploy một service vào một cluster. Một mobile app được phát hành qua app store có thể tiếp tục chạy trên thiết bị người dùng, còn backend được deploy nhiều lần độc lập. Một SDK hoặc desktop client được phân phối cho khách hàng cũng có vòng đời release riêng.

**Supported version là chính sách của tổ chức.** Pact Broker có thể lưu deployment/release records và hỗ trợ chọn versions dựa trên chúng, nhưng không tự biết cam kết hỗ trợ sản phẩm của công ty là N-1, N-2 hay 18 tháng. Team phải xác định chính sách đó và cập nhật dữ liệu lifecycle phù hợp.

## 3. Ví dụ: backend mới nhưng consumer cũ vẫn còn hoạt động

Giả sử checkout-service có nhiều bản:

| Consumer version | Trạng thái | Cách sử dụng |
| --- | --- | --- |
| 4.6.0 | Đã release, một số thiết bị/khách hàng còn dùng | Vẫn gọi GET stock v1. |
| 4.7.2 | Đang deploy production | Gọi GET stock và xử lý response lỗi theo schema cũ. |
| 4.8.0 | Đã release, rollout theo nhóm | Bổ sung POST reservation. |
| 4.9.0 | Main branch, chưa release | Đang phát triển luồng reservation mới. |

Inventory-service dự định phát hành provider version 7.2.0 và bỏ field legacyStockLabel. Dù checkout 4.9.0 trên main không dùng field này, checkout 4.6.0 hoặc 4.7.2 vẫn có thể cần nó.

Nếu provider CI chỉ verify pact mới nhất của checkout, nó có thể báo PASS rồi deploy 7.2.0. Những consumer cũ vẫn đang chạy sẽ gặp lỗi sau deployment.

**Nguyên nhân gốc là phạm vi tương thích đã bị thu hẹp sai.** Một phiên bản consumer không còn là main branch vẫn có thể đang deployed, đã released hoặc còn trong thời gian hỗ trợ.

### Bản đồ trạng thái

~~~text
checkout 4.6.0  -- released, còn người dùng
checkout 4.7.2  -- deployed production
checkout 4.8.0  -- released, rollout dần
checkout 4.9.0  -- main branch, chưa release

                 |
                 v
          inventory-service 7.2.0
          cần giữ contract của các
          consumer versions liên quan
~~~

## 4. Một version có thể có nhiều trạng thái theo thời gian

Không nên mô hình hóa vòng đời ứng dụng thành một nhãn duy nhất như latest, production hoặc released. Một version có thể trải qua nhiều sự kiện:

~~~text
Build
  |
  v
Publish pact (nếu là consumer)
  |
  v
Verify compatibility
  |
  v
Deploy staging
  |
  v
Release to users / rollout
  |
  v
Deploy production
  |
  v
Replace old version
  |
  v
End of support / retire
~~~

Đường đi cụ thể phụ thuộc sản phẩm. Với backend service, release và deployment có thể gần như cùng thời điểm. Với mobile app, release ra store trước, người dùng cập nhật trong nhiều tuần; backend deployment không thể giả định mọi client đã chuyển version. Với SDK, version được phát hành cho các đội khác nhưng ứng dụng tiêu thụ có thể deploy sau đó.

**Pact Broker không tự suy ra toàn bộ chuỗi này từ Git tags.** CI/CD hoặc release automation cần ghi nhận các sự kiện lifecycle mà team dùng làm cơ sở tương thích.

## 5. Deployment trong Pact Broker

Deployment record cho biết một **pacticipant version đã được triển khai vào một environment**. Ví dụ:

~~~bash
# Ghi nhận sau khi checkout-service 4.7.2 deploy production thành công.
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version 4.7.2 \
  --environment production
~~~

Ý nghĩa:

- **pacticipant:** tên ứng dụng đã được publish lên Broker.
- **version:** version đã deploy; phải khớp version được dùng khi publish pact.
- **environment:** môi trường đích mà Broker quản lý, ví dụ production hoặc staging.

**Chỉ ghi nhận sau khi deployment thực sự thành công.** Nếu ghi trước khi rollout hoàn tất, Broker có thể coi version đã deployed trong khi ứng dụng chưa thực sự phục vụ traffic. Nếu deploy thất bại nhưng vẫn record, dữ liệu lifecycle trở nên sai.

### Deployment không nhất thiết thay thế mọi version cũ ngay lập tức

Trong rolling deployment, một khoảng thời gian có thể tồn tại:

~~~text
production:
  checkout 4.7.2 -> một phần instance
  checkout 4.8.0 -> một phần instance
~~~

Hoặc trong canary:

~~~text
production:
  95% traffic -> checkout 4.7.2
   5% traffic -> checkout 4.8.0
~~~

Nếu hai version cùng phục vụ traffic, cả hai có thể cần được xem xét trong chính sách tương thích. Cách Broker lưu/hiển thị các deployment records phụ thuộc workflow và cách tổ chức cập nhật environment. Đừng giả định chỉ cần record version mới là mọi version cũ tự động hết được hỗ trợ nếu thực tế rollout vẫn còn traffic cũ.

## 6. Release trong Pact Broker

Release record thể hiện một version đã được **phát hành/cho phép sử dụng** theo vòng đời mà tổ chức lựa chọn. Nó hữu ích khi trạng thái phát hành không thể biểu diễn đầy đủ bằng một deployment record.

Ví dụ một mobile app:

~~~bash
# Ghi nhận mobile client 4.9.0 đã được release.
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version 4.9.0 \
  --environment production
~~~

Lệnh minh họa trên cần dùng theo phiên bản Pact Broker CLI và quy ước environment của dự án. Ý nghĩa quan trọng là **release record không khẳng định mọi thiết bị đã cài version đó**. Nó nói rằng version đã được phát hành vào phạm vi môi trường/lifecycle được ghi nhận.

### Khi nào release khác deployment?

| Tình huống | Release | Deployment |
| --- | --- | --- |
| Mobile app phát hành trên store | Có thể ghi nhận release khi bản app được phát hành | Không có backend deployment tương ứng cho từng thiết bị. |
| SDK phát hành lên artifact repository | Version được release để đội khác sử dụng | Ứng dụng dùng SDK sẽ được deploy độc lập. |
| Backend service deploy trực tiếp | Tổ chức có thể xem release và deployment cùng thời điểm | Version được đưa vào cluster/environment. |
| Feature flag mở cho nhóm người dùng | Có thể xem là release capability theo policy | Backend có thể đã deploy từ trước. |

Không phải workflow nào cũng cần cả hai record. Nếu release và deployment luôn là cùng một sự kiện trong sản phẩm, nhóm có thể chọn cách ghi nhận nhất quán. Nếu release có ý nghĩa riêng, ghi rõ cả hai để Broker phản ánh đúng vòng đời.

## 7. Supported version là chính sách, không phải trạng thái tự suy ra

Một nhóm có thể định nghĩa:

- Backend hỗ trợ **hai major API versions** gần nhất.
- Mobile app hỗ trợ các bản đã release trong **12 tháng** gần nhất.
- SDK hỗ trợ hai minor versions gần nhất.
- Partner integration phải được hỗ trợ đến hết thời hạn hợp đồng.
- Consumer cũ chỉ được loại khỏi phạm vi sau khi đã thông báo và có xác nhận migration.

Đây là **chính sách hỗ trợ**. Broker cung cấp dữ liệu deployment/release và pact verification để nhóm thực thi chính sách, nhưng không tự hiểu thời hạn hoặc cam kết kinh doanh này.

### Ba câu hỏi khi xác định version còn được hỗ trợ

1. **Có đang chạy/được sử dụng không?** Dữ liệu deployment hoặc release có phản ánh điều đó không?
2. **Có còn trong thời hạn hỗ trợ không?** Product/support policy có quy định thời điểm kết thúc không?
3. **Có cần provider giữ tương thích không?** Có consumer pact hoặc nghĩa vụ tích hợp nào vẫn còn hiệu lực không?

Một version đã lâu không deploy nhưng vẫn được khách hàng sử dụng có thể vẫn phải hỗ trợ. Ngược lại, một version từng release nhưng đã hết hỗ trợ và không còn người dùng có thể được loại khỏi policy sau quy trình retire rõ ràng.

## 8. Consumer versions được chọn theo deployed hoặc released

Khi provider verification dùng consumer version selector như deployedOrReleased, Pact Broker có thể chọn các consumer versions đã được ghi nhận deployed/released theo dữ liệu lifecycle mà Broker có. Điều này giúp provider không chỉ kiểm tra main branch mà còn giữ tương thích với consumer versions đã đưa vào sử dụng.

Ví dụ:

~~~text
checkout-mobile:
  4.6.0 -> released production
  4.7.0 -> released production
  4.8.0 -> main branch, chưa release

inventory-service provider CI:
  mainBranch
  deployedOrReleased
~~~

Tập được chọn có thể bao gồm:

- Consumer version 4.8.0 từ main branch.
- Consumer versions 4.6.0 và 4.7.0 được ghi nhận released.

Đây là cách bảo vệ cả **hướng phát triển mới** và **phiên bản đã phát hành**.

**Chú ý:** deployedOrReleased là selector dựa trên dữ liệu deployment/release mà Broker biết; đừng tự hiểu nó là “chỉ versions đang chạy production” nếu không có giới hạn môi trường/policy cụ thể. Nếu cần một quyết định cho production, hãy kết hợp selector policy phù hợp với dữ liệu environment và can-i-deploy tới production.

## 9. Vì sao phải verify nhiều phiên bản consumer?

Một provider API có thể có nhiều consumer cùng dùng:

~~~text
inventory-service
  ^          ^             ^
  |          |             |
checkout   mobile       warehouse-ui
4.7.2      4.6.0         2.3.1
4.8.0      4.7.0         2.4.0
~~~

Các consumer versions có thể phụ thuộc vào contract khác nhau:

| Consumer version | Phụ thuộc |
| --- | --- |
| checkout 4.7.2 | Response có legacyStockLabel. |
| checkout 4.8.0 | Không còn dùng legacyStockLabel, có gọi POST reservation. |
| mobile 4.6.0 | Dùng status 200 và field available dạng integer. |
| mobile 4.7.0 | Có thêm xử lý 409 và field backorder. |
| warehouse-ui 2.3.1 | Dùng warehouseName trong response. |

Provider mới chỉ tương thích nếu đáp ứng **tập consumer versions mà tổ chức vẫn cam kết hỗ trợ**. Việc main branch của checkout đã bỏ field cũ không có nghĩa mobile hoặc warehouse-ui cũng đã bỏ.

### Không phải lúc nào cũng cần hỗ trợ mọi version lịch sử

Giữ tương thích vô hạn sẽ làm provider khó tiến hóa. Team cần có **support window** và quy trình deprecation:

1. Xác định version đang được deploy/released.
2. Xác định version nào còn trong thời hạn hỗ trợ.
3. Thông báo consumer và đưa ra thời điểm ngừng hỗ trợ.
4. Theo dõi migration và deployment records.
5. Chỉ loại contract cũ khỏi policy khi đã hết nghĩa vụ hỗ trợ.

Selectors không thay thế quyết định sản phẩm này; chúng giúp chuyển quyết định thành tập pact có thể kiểm chứng.

## 10. can-i-deploy nhìn vào deployment/release như thế nào?

can-i-deploy trả lời liệu một version dự định deploy có bằng chứng tương thích với các version liên quan trong environment hay không, dựa trên pact và verification results được lưu trên Broker.

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version 7.2.0 \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Lệnh này minh họa cổng kiểm tra trước khi triển khai inventory-service 7.2.0 vào production. Broker cần biết những consumer/provider versions liên quan đã deploy/released ở environment đó và có verification results phù hợp.

**can-i-deploy không tự chạy provider tests.** Nó truy vấn dữ liệu đã được publish. Nếu provider verification chưa chạy, kết quả tương thích có thể thiếu. Nếu deployment records sai, câu trả lời cũng có thể không phản ánh thực tế.

### Phân biệt ba thao tác

| Thao tác | Tác dụng |
| --- | --- |
| pact-broker publish | Công bố pact được sinh từ consumer version. |
| Provider verification + publish result | Ghi nhận provider version đã/không đáp ứng pact. |
| pact-broker can-i-deploy | Đánh giá khả năng deploy version vào environment dựa trên dữ liệu Broker. |

Không thể thay bước publish verification bằng record-deployment. Ghi deployment chỉ ghi nhận version đã được đưa vào environment; nó không chứng minh version tương thích.

## 11. Ví dụ rollout với nhiều consumer versions

Giả sử checkout-mobile 4.6 và 4.7 cùng còn được hỗ trợ:

~~~text
checkout-mobile 4.6  ---\
                        +--> inventory-service
checkout-mobile 4.7  ---/
~~~

Inventory 7.2 muốn đổi:

~~~json
{
  "sku": "SKU-123",
  "available": "7"
}
~~~

Trong contract cũ, available là integer. Dù 7.2 vẫn trả status 200 và JSON hợp lệ, nó đã đổi kiểu từ number sang string.

Một quy trình triển khai an toàn:

1. Consumer versions 4.6/4.7 đã publish pact theo version riêng.
2. Provider CI chọn pact của những versions còn deployed/released và main branch.
3. Inventory 7.2 chạy provider verification.
4. Matcher integer của pact 4.6/4.7 phát hiện mismatch.
5. Provider sửa serialization hoặc phối hợp consumer migration trước khi deploy.
6. Sau khi provider verification đủ và can-i-deploy cho production PASS, pipeline mới triển khai.
7. Khi rollout thành công, record deployment inventory 7.2.

Nếu 4.6 đã hết support, không còn deployed/released theo policy và không còn nghĩa vụ tích hợp, team có thể retire version đó. **Không xóa pact/record chỉ để làm build xanh**; phải có bằng chứng version đã rời khỏi phạm vi hỗ trợ.

## 12. Blue-green, canary và rolling deployment

Nhiều version có thể cùng tồn tại ngay cả khi team chỉ phát hành một release:

### Rolling deployment

Các instance được thay dần:

~~~text
T0: provider P1 = 100%
T1: provider P1 = 60%, P2 = 40%
T2: provider P2 = 100%
~~~

Trong T1, cả P1 và P2 đều phục vụ traffic. P2 cần tương thích với contract mà consumer đang dùng; các request có thể đi tới hai version khác nhau.

### Canary deployment

~~~text
P1 nhận 95% traffic
P2 nhận  5% traffic
~~~

Canary có thể kiểm tra version mới trên một phần traffic, nhưng không làm các consumer cũ biến mất. Nếu P2 xóa field mà consumer C1 cần, 5% request được route tới P2 có thể lỗi ngay.

### Blue-green deployment

Blue và green có thể cùng được khởi động; traffic chuyển từ một màu sang màu còn lại. Khi rollback, version trước có thể hoạt động trở lại. Chính sách tương thích cần xem xét cả đường rollback.

**Pact Broker ghi nhận lifecycle ở cấp pacticipant version và environment**, không tự đo tỷ lệ traffic 95/5 hay trạng thái từng pod. Hệ thống deployment cần quyết định lúc nào record version mới và cách phản ánh version cũ còn hoạt động trong giai đoạn rollout.

## 13. Release của mobile app và SDK

Đây là nơi phân biệt release với deployment rõ nhất.

### Mobile app

Một mobile app có thể được release qua App Store/Google Play. Người dùng cập nhật theo tốc độ riêng; backend không thể ép mọi thiết bị nâng cấp đồng thời. Version 4.6 có thể tiếp tục gọi API trong khi 4.9 đã được phát hành.

### SDK hoặc thư viện

SDK 3.1.0 có thể được publish lên artifact repository. Nhiều ứng dụng khác nhau sẽ tích hợp SDK đó và deploy theo lịch riêng. Việc release SDK không đồng nghĩa mọi consumer app đã deploy version mới.

### Partner integration

Đối tác có thể đã nhận bản client 2.8.0 nhưng chỉ triển khai vào hệ thống của họ sau vài tuần. Trong thời gian đó, provider vẫn phải tuân thủ contract mà partner đang dùng.

Trong những trường hợp này, **release record có thể quan trọng ngay cả khi không có deployment record tương ứng trong môi trường backend**. Team cần định nghĩa environment/lifecycle sao cho Broker phản ánh đúng phạm vi người dùng version đã được phát hành.

## 14. Provider API tiến hóa khi nhiều version được hỗ trợ

Giả sử API hiện tại:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

Consumer mới không còn dùng legacyStockLabel, nhưng consumer cũ vẫn cần field này. Một chiến lược **expand-contract**:

1. **Expand:** provider giữ field cũ, bổ sung field mới nếu cần.
2. **Migrate:** consumer mới chuyển sang field mới; publish pact version mới.
3. **Observe:** theo dõi các consumer versions còn deployed/released và verification results.
4. **Deprecate:** thông báo field cũ sắp ngừng, có thời hạn.
5. **Contract:** chỉ bỏ field khi các consumer cần nó đã được nâng cấp/hết support và policy cho phép.

Không nên xóa field ngay khi main branch của một consumer bỏ sử dụng. Main branch chỉ đại diện hướng phát triển, không đại diện mọi client đã release.

### Một field có thể được giữ vì rollback

Ngay cả khi production hiện tại chỉ chạy consumer 4.8, đội có thể vẫn cần rollback về 4.7 trong một khoảng thời gian. Nếu provider đã xóa field mà 4.7 cần, rollback consumer có thể làm lỗi. Chính sách hỗ trợ cần nêu rõ **rollback window** và giữ pact version tương ứng trong selection policy.

## 15. Ghi nhận lifecycle đúng thời điểm

~~~mermaid
flowchart TD
    A["Build version"] --> B["Publish pact nếu là consumer"]
    B --> C["Provider verification"]
    C --> D["can-i-deploy"]
    D --> E{"Được phép deploy?"}
    E -->|Không| F["Dừng rollout"]
    E -->|Có| G["Deploy vào environment"]
    G --> H{"Deployment thành công?"}
    H -->|Không| I["Xử lý/rollback, không record version mới như thành công"]
    H -->|Có| J["record-deployment"]
    J --> K{"Có sự kiện release riêng?"}
    K -->|Có| L["record-release theo policy"]
    K -->|Không| M["Theo dõi version và hỗ trợ"]
    L --> M
~~~

### Ghi nhận deployment sau khi triển khai thành công

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --environment production
~~~

### Ghi nhận release khi version đã được phát hành

~~~bash
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version "$MOBILE_VERSION" \
  --environment production
~~~

Hai lệnh là ví dụ CLI trong CI/CD; cần xác nhận cú pháp và environment conventions theo Pact Broker CLI đang dùng. Không chạy record-deployment hoặc record-release trước khi sự kiện thực tế xảy ra.

### Điều gì xảy ra khi deploy thất bại?

Nếu can-i-deploy PASS nhưng rollout thất bại, không record version như thể deployment đã thành công. Nếu rollout một phần, hãy xác định cách nhóm biểu diễn trạng thái này; không giả định một lệnh record phản ánh tỷ lệ traffic. Nếu rollback, cập nhật deployment state theo thao tác lifecycle được Broker/CLI phiên bản đó hỗ trợ để dữ liệu phản ánh version thực sự đang hoạt động.

## 16. Quản lý version cũ: deprecate, retire và hết hỗ trợ

Một phiên bản không tự biến mất khỏi phạm vi tương thích chỉ vì đã có bản mới. Cần một quy trình:

1. **Announce deprecation:** thông báo field/API/version sắp ngừng hỗ trợ.
2. **Set deadline:** thời điểm kết thúc support window.
3. **Identify consumers:** tìm những consumer versions có pact còn phụ thuộc contract cũ.
4. **Track migration:** theo dõi release/deployment records và verification của version mới.
5. **Confirm retirement:** xác nhận consumer cũ đã ngừng sử dụng hoặc hết nghĩa vụ hỗ trợ.
6. **Update lifecycle data:** cập nhật trạng thái release/deployment theo cơ chế Broker và quy trình tổ chức.
7. **Remove old behavior:** chỉ sau khi policy cho phép.

Không xóa deployment/release record tùy tiện chỉ để deployedOrReleased không còn chọn version cũ. Dữ liệu lifecycle phải phản ánh thực tế. Nếu một version vẫn được sử dụng, loại nó khỏi selection sẽ che rủi ro thay vì giải quyết.

### Supported versions không nhất thiết là tất cả lịch sử

Một chính sách ví dụ:

~~~text
Mobile:
  hỗ trợ 3 major versions gần nhất
  và các bản security fix trong 12 tháng

Backend:
  hỗ trợ tất cả consumer versions đang deployed
  và các release còn trong support window

Partner:
  hỗ trợ đến hết thời hạn tích hợp theo hợp đồng
~~~

Đây là ví dụ policy nội bộ; Pact Broker không áp đặt quy tắc này. Cần chuyển nó thành selector, environment, release records và quy trình retire rõ ràng.

## 17. Consumer version selectors liên quan thế nào?

Trong provider verification, selectors quyết định pact của consumer versions nào sẽ được tải. Một policy thường kết hợp:

- **mainBranch:** kiểm tra consumer versions trên nhánh chính.
- **deployedOrReleased:** kiểm tra versions được Broker ghi nhận đã deployed hoặc released.
- **matchingBranch:** kiểm tra consumer branch tương ứng provider branch trong workflow phối hợp.
- **branch/tag cụ thể:** khi cần bảo vệ release train hoặc một dòng phiên bản cụ thể.

Nhiều selectors thường tạo thành **hợp các tập versions được chọn**, không phải một điều kiện AND bắt mỗi version đồng thời nằm ở main, đang deploy và ở feature branch.

Ví dụ:

~~~text
Consumer checkout:
  C1 -> released production
  C2 -> deployed production
  C3 -> main
  C4 -> matching feature branch

Provider CI:
  mainBranch
  deployedOrReleased
  matchingBranch
~~~

Tập pact có thể bao gồm C1, C2, C3 và C4 nếu metadata/version phù hợp và Broker hỗ trợ selector đó. Điều này giúp bảo vệ nhiều trạng thái vòng đời, nhưng **selector không tự biết version nào được support theo cam kết kinh doanh** nếu nhóm chưa ghi nhận đúng dữ liệu.

## 18. Provider version cũng có thể cùng tồn tại

Không chỉ consumer, provider cũng có thể có nhiều version cùng hoạt động trong deployment:

~~~text
inventory-service:
  7.1.0 -> 40% instances
  7.2.0 -> 60% instances
~~~

Trong rollout, hai version provider cùng phục vụ request. Một consumer version có thể gửi request tới P1 hoặc P2 tùy load balancer. P2 cần tương thích với contract mà consumer đang dùng; P1 vẫn cần duy trì hành vi trong thời gian còn traffic.

**Provider version trên Pact Broker** nên nhận diện build/commit của code đã được test. Nó không phải một nhãn duy nhất cho toàn bộ cluster. Deployment records cho biết version nào được đưa vào environment theo quy trình ghi nhận; việc một cluster đang chạy nhiều version cần được phản ánh bởi pipeline/orchestrator và chính sách lifecycle tương ứng.

### Đừng gộp hai provider builds thành một version

Nếu P1 và P2 có code khác nhau nhưng CI publish verification với cùng provider version string, Broker không thể phân biệt bằng chứng nào thuộc code nào. Dùng commit SHA/build ID bất biến cho mỗi build cần kiểm tra.

## 19. Blue-green và rollback: compatibility đi theo cả đường quay lui

Ví dụ:

~~~text
Blue: inventory 7.1.0 đang phục vụ
Green: inventory 7.2.0 được deploy và verify
Switch traffic -> Green
Rollback nếu có sự cố -> Blue
~~~

Nếu 7.2.0 đã xóa response field mà consumer 4.7 cần, green có thể fail ngay sau khi chuyển traffic. Nếu team rollback consumer về 4.7 trong lúc provider chỉ còn hỗ trợ contract mới, hệ thống lại lỗi theo chiều ngược.

Một kế hoạch rollout tốt cần kiểm tra:

- Consumer versions đang phục vụ traffic.
- Consumer versions có thể rollback về.
- Provider version mới có tương thích với cả hai không.
- Có giữ hành vi cũ trong rollback window không.
- Deployment records sau switch/rollback phản ánh đúng environment.

can-i-deploy là cổng dựa trên dữ liệu Broker; nó không tự hiểu chiến lược rollback nếu các version rollback không được biểu diễn trong lifecycle/selector policy.

## 20. Ví dụ pipeline CI/CD có deployment và release riêng

Giả sử mobile consumer build 4.9.0 và backend provider inventory 7.2.0.

### Consumer pipeline

~~~text
1. Run Pact consumer tests
2. Publish pact with checkout-mobile version 4.9.0 and branch
3. can-i-deploy checkout-mobile 4.9.0 to production
4. Release mobile app to store
5. After release is confirmed, record-release checkout-mobile 4.9.0
~~~

### Provider pipeline

~~~text
1. Build inventory-service 7.2.0
2. Fetch pacts from Broker using required consumer selectors
3. Run provider verification
4. Publish verification results with provider version 7.2.0
5. can-i-deploy inventory-service 7.2.0 to production
6. Deploy provider
7. After deployment succeeds, record-deployment inventory-service 7.2.0
~~~

Ở đây, **release mobile app** và **deploy inventory backend** là hai sự kiện riêng. Có thể người dùng vẫn chạy mobile 4.8.0 trong lúc backend đã lên 7.2.0; provider cần giữ contract cho version mobile còn được hỗ trợ.

## 21. Những lỗi thường gặp trong dữ liệu lifecycle

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Provider CI chỉ verify pact main mới | Không chọn deployed/released versions | Bổ sung selector và cập nhật lifecycle records. |
| Mobile version đang được dùng nhưng không được chọn | Chỉ ghi deployment backend, bỏ release mobile | Record release cho mobile theo policy. |
| can-i-deploy PASS nhưng người dùng cũ lỗi | Consumer version không được ghi nhận hoặc không còn trong scope | Kiểm tra release records, support policy và pact. |
| can-i-deploy chặn version mới dù tương thích | Broker có records stale hoặc pact chưa publish/verify | Đối chiếu versions, environments và kết quả. |
| Record deployment trước khi rollout xong | Pipeline cập nhật lifecycle quá sớm | Chuyển record sau bước deploy thành công. |
| Rollback xong Broker vẫn báo version mới deployed | Không cập nhật lifecycle sau rollback | Dùng thao tác quản lý deployment được hỗ trợ để phản ánh trạng thái thật. |
| Dùng latest cho mọi build | Provider versions khác code bị trùng định danh | Dùng commit/build ID bất biến. |
| Version release nhưng chưa có pact | Consumer build không chạy test/publish | Bảo đảm release pipeline yêu cầu artifact pact phù hợp. |
| Bỏ field cũ ngay sau khi main consumer đổi | Quên các versions cũ còn support | Duy trì expand-contract và kiểm tra toàn bộ tập versions. |
| Chọn tất cả version lịch sử vô thời hạn | Không có policy retire/deprecation | Xác định support window và quy trình ngừng hỗ trợ. |

### Debug theo thứ tự

1. Xác định consumer versions thực tế đang deployed/released.
2. Kiểm tra Broker có record đúng version/environment không.
3. Xác nhận selectors/provider verifier đã chọn các pact tương ứng.
4. Xem provider verification results gắn với provider version nào.
5. Kiểm tra can-i-deploy đang nhắm đúng version và environment.
6. Nếu có rollback/rollout một phần, xác nhận lifecycle data phản ánh đúng trạng thái.
7. Chỉ kết luận một version hết hỗ trợ khi có policy và bằng chứng retire.

## 22. Bài tập tình huống

Một hệ thống có các version:

| Ứng dụng | Version | Trạng thái |
| --- | --- | --- |
| checkout-mobile | 4.6.0 | Released, vẫn có người dùng. |
| checkout-mobile | 4.7.0 | Released gần đây, rollout dần. |
| checkout-mobile | 4.8.0 | Main branch, chưa release. |
| inventory-service | 7.1.0 | Deployed production. |
| inventory-service | 7.2.0 | Build mới, chuẩn bị deploy. |

Inventory 7.2 muốn bỏ field legacyStockLabel. Consumer 4.8 không dùng field này, nhưng 4.6 vẫn dùng.

### Nhiệm vụ A: phân biệt trạng thái

- 4.6 và 4.7 là **released**; điều đó không chứng minh tất cả thiết bị đã nâng cấp.
- 4.8 là **main branch**, chưa release; đây là hướng phát triển mới.
- 7.1 đang **deployed** trong production.
- 7.2 mới là build chuẩn bị deploy, chưa được ghi nhận là deployed.

### Nhiệm vụ B: chọn hợp đồng

Thiết kế provider verification policy để kiểm tra main branch và consumer versions đã release. Vì 4.6 còn người dùng, pact của version này cần được chọn nếu nó nằm trong support policy. Nếu chỉ chọn 4.8, provider có thể báo xanh nhưng phá 4.6.

### Nhiệm vụ C: cổng triển khai

Trước khi deploy 7.2:

1. Lấy pact của 4.6, 4.7 và 4.8 theo selectors/policy.
2. Verify provider version 7.2 trên các pact đã chọn.
3. Nếu pact 4.6 fail, giữ field hoặc thực hiện migration/deprecation trước.
4. Chạy can-i-deploy 7.2 vào production.
5. Chỉ sau deployment thành công mới record-deployment 7.2.

### Nhiệm vụ D: kết thúc hỗ trợ 4.6

Sau khi user base 4.6 đã giảm về ngưỡng cho phép, team thông báo deprecation, theo dõi migration, xác nhận hết support và cập nhật lifecycle records. Chỉ khi đó mới bỏ pact 4.6 khỏi phạm vi versions cần bảo vệ theo policy.

### Câu hỏi kiểm tra

1. Release mobile 4.7 có đồng nghĩa mọi thiết bị đã deploy 4.7 không?
2. Một backend deployment mới có tự làm các consumer release cũ hết được hỗ trợ không?
3. record-deployment có thay thế provider verification không?
4. Provider CI PASS với main consumer có đủ chứng minh mọi consumer đang chạy production tương thích không?
5. Một provider version string giống nhau có thể đại diện an toàn cho hai commit khác code không?

**Đáp án:** (1) Không. Release không đồng nghĩa mọi thiết bị đã cập nhật. (2) Không. Support policy quyết định. (3) Không; nó chỉ ghi nhận deployment. (4) Không nếu còn consumer versions khác chưa được chọn/verify. (5) Không; version phải truy vết được build thực tế.

## 23. Checklist vận hành nhiều phiên bản được hỗ trợ

- [ ] Có định nghĩa rõ application version, deployment, release và supported version.
- [ ] Mỗi pacticipant version có định danh build/commit có thể truy vết.
- [ ] Consumer pact được publish trước khi release/deploy theo workflow.
- [ ] Deployment được record sau khi rollout thành công.
- [ ] Release được record khi version thực sự được phát hành theo policy.
- [ ] Mobile/SDK/partner releases không bị bỏ sót chỉ vì không có backend deployment tương ứng.
- [ ] Consumer versions còn chạy hoặc còn support được đưa vào selection policy.
- [ ] Provider verification chọn pact main branch và deployed/released versions theo yêu cầu.
- [ ] Matching branch được dùng khi cần phối hợp feature rollout.
- [ ] can-i-deploy nhắm đúng version và environment đích.
- [ ] Verification result được publish với provider version đúng.
- [ ] Không dùng latest hoặc version string tái sử dụng cho nhiều build khác code.
- [ ] Rolling/canary/blue-green có chính sách giữ tương thích cho versions cùng tồn tại.
- [ ] Rollback versions được tính trong support window khi cần.
- [ ] Có quy trình deprecation, end-of-support và retire rõ ràng.
- [ ] Lifecycle records được cập nhật sau rollback/rollout thay đổi.
- [ ] Không xóa records để làm build xanh khi version vẫn còn sử dụng.
- [ ] Provider API dùng expand-contract khi cần migration nhiều consumer versions.
- [ ] CI kiểm tra số pact/interaction thực sự được tải và verify.
- [ ] Các consumer versions được hỗ trợ có verification evidence phù hợp.

## 24. Tổng kết

**Deployment** ghi nhận một version đã được đưa vào chạy ở môi trường; **release** ghi nhận version đã được phát hành/cho phép sử dụng; **supported version** là quyết định chính sách về những phiên bản tổ chức vẫn cam kết tương thích. Một version release có thể chưa được mọi người dùng cập nhật, và nhiều versions có thể cùng tồn tại trong rollout hoặc support window.

Vòng đời tương thích với Pact Broker:

~~~text
Build consumer version
    -> publish pact
    -> release/deploy consumer khi phù hợp
    -> record-release / record-deployment
    -> provider chọn pact của versions cần hỗ trợ
    -> provider verification theo provider version
    -> publish verification result
    -> can-i-deploy vào environment đích
    -> deploy provider
    -> record-deployment sau khi thành công
    -> deprecate/retire version cũ theo policy
~~~

Ba nguyên tắc quan trọng:

1. **Không suy “main mới nhất” là “consumer duy nhất đang dùng”.** Cần bảo vệ các consumer versions đã release/deployed và còn support.
2. **Không ghi nhận lifecycle sớm hoặc sai.** Broker chỉ đưa ra đánh giá đáng tin khi deployment/release records phản ánh thực tế.
3. **Không bỏ contract cũ trước khi hết nghĩa vụ hỗ trợ.** Dùng Pact verification, expand-contract, can-i-deploy và support window để chuyển đổi có kiểm soát.

Khi quản lý rõ deployment, release và supported versions, các nhóm Java/Spring có thể triển khai provider mới mà vẫn duy trì tương thích cho consumer cũ, kể cả khi rolling deployment, canary, mobile release hoặc rollback khiến nhiều phiên bản cùng tồn tại.
