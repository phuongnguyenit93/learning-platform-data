# Tích hợp quản lý chất lượng, bảo mật hoặc chi phí khi có nhu cầu

## Mục tiêu học tập

Sau bài học thuộc chương **Tích hợp DevOps** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Xác định vấn đề cần giải quyết trước khi chọn plugin chất lượng, bảo mật hoặc FinOps.
2. Phân biệt tính năng cốt lõi của Backstage với plugin bên thứ ba và integration do tổ chức tự xây dựng.
3. Chọn plugin theo nguồn dữ liệu, khả năng tương thích phiên bản, mô hình frontend/backend và mức độ bảo trì.
4. Liên kết kết quả SonarQube với Component trong Software Catalog.
5. Hiển thị cảnh báo GitHub code scanning và Dependabot bằng Security Insights.
6. Đưa dữ liệu billing vào Cost Insights qua CostInsightsApi.
7. Quản lý credential, quyền truy cập, annotation và cấu hình theo môi trường.
8. Kiểm thử tính đúng đắn, độ mới và khả năng truy vết của dữ liệu hiển thị trong Backstage.
9. Xây dựng quy trình vận hành để kết quả tích hợp dẫn tới hành động cải thiện cụ thể.

## 1. Vì sao không phải Component nào cũng cần mọi tích hợp?

Backstage là developer portal có thể kết nối nhiều công cụ trong chuỗi DevOps. Tuy nhiên, một trang entity chỉ nên hiển thị thông tin phục vụ quyết định của người dùng. Nếu mọi Component đều có hàng chục tab và widget, developer khó nhận ra việc gì cần xử lý trước.

Trước khi thêm tích hợp, hãy xác định câu hỏi mà nhóm muốn trả lời:

- **Chất lượng mã:** Component có lỗi chất lượng, technical debt hoặc quality gate chưa đạt không?
- **Bảo mật:** Repository có vulnerability, code scanning alert hoặc dependency alert cần xử lý không?
- **Chi phí:** Nhóm nào đang tiêu thụ cloud cost, chi phí tăng ở đâu và thay đổi nào có thể giảm chi phí?

Mỗi câu hỏi cần một nguồn dữ liệu có thẩm quyền, một cách liên kết dữ liệu với Catalog entity và một người chịu trách nhiệm xử lý kết quả.

Ví dụ với hệ thống Payments:

- SonarQube cung cấp quality metrics của repository payments-api.
- GitHub Security/Dependabot cung cấp các cảnh báo bảo mật của repository.
- Hệ thống billing cung cấp chi phí theo team, project hoặc resource; Cost Insights trình bày số liệu theo cách gắn với Catalog entities.

Các tích hợp này bổ sung dữ liệu cho developer portal. Chúng không thay thế scanner, billing platform, policy engine hoặc quy trình remediation ở hệ thống gốc.

## 2. Chọn đúng loại tích hợp

Có thể bắt đầu từ ba nhóm nhu cầu:

| Nhu cầu | Dữ liệu cần xem | Ví dụ công cụ/plugin | Vị trí hiển thị thường gặp |
| --- | --- | --- | --- |
| Chất lượng | Bugs, vulnerabilities, code smells, coverage, technical debt, quality gate | SonarQube / SonarCloud | Entity card hoặc Code Quality tab |
| Bảo mật | Code scanning alerts, dependency vulnerabilities, severity, trạng thái xử lý | GitHub Security Insights, Dependabot, Snyk, Dependency-Track | Security tab hoặc entity overview |
| Chi phí | Daily cost, trend, phân bổ theo team/service, anomaly, saving opportunities | Cost Insights và billing data client | Cost Insights page, team view hoặc entity card tùy plugin |

Không nên chọn plugin chỉ vì tên sản phẩm quen thuộc. Hãy kiểm tra:

1. Plugin lấy dữ liệu từ đúng sản phẩm và edition mà tổ chức đang dùng không?
2. Plugin hỗ trợ phiên bản Backstage và frontend system hiện tại không?
3. Plugin cần frontend package, backend package hay cả hai?
4. Dữ liệu được lấy bằng backend service token hay danh tính của người dùng?
5. Plugin có yêu cầu annotation hoặc metadata trên Catalog entity không?
6. Dữ liệu được cập nhật theo lịch, theo lần mở trang hay theo webhook?
7. Plugin có được duy trì và có hướng dẫn nâng cấp không?
8. Có thể kiểm thử và hỗ trợ khi nguồn dữ liệu ngừng hoạt động không?

Backstage Plugin Directory có các nhóm Code Quality, Security và FinOps để tìm giải pháp. Danh sách plugin cộng đồng rất đa dạng nhưng không có nghĩa tất cả plugin đều được core Backstage kiểm duyệt. Cần đọc README, changelog, package metadata, issue và license trước khi đưa vào production.

## 3. Kiến trúc tích hợp chung

Một tích hợp thường có bốn phần: nguồn dữ liệu, cơ chế xác thực, liên kết với Catalog entity và giao diện hiển thị.

~~~mermaid
flowchart LR
    SRC["Công cụ DevOps<br/>Quality / Security / Billing"] --> AUTH["API hoặc connector<br/>Token / OAuth / Service identity"]
    AUTH --> MAP["Mapping với Catalog entity<br/>Annotation / Repo URL / Owner"]
    MAP --> API["Backend hoặc frontend API client"]
    API --> UI["Entity card / Tab / Dashboard"]
    UI --> ACT["Owner xử lý finding<br/>Remediation / Optimization"]
    CAT["Software Catalog"] --> MAP
~~~

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Nguồn dữ liệu | Số liệu nào là source of truth? |
| Credential | Token thuộc service account hay người dùng? |
| Entity mapping | Dữ liệu của công cụ tương ứng với Component/API/System nào? |
| Frontend | Kết quả xuất hiện ở đâu và ai nhìn thấy? |
| Ownership | Ai chịu trách nhiệm xử lý finding hoặc chi phí bất thường? |
| Freshness | Dữ liệu được cập nhật khi nào và hiển thị timestamp ở đâu? |

### 3.1. Dùng Catalog entity làm điểm nối

Software Catalog cung cấp định danh ổn định cho Component, API, System, Resource, Group và User. Tích hợp nên dùng metadata hoặc annotation để liên kết dữ liệu công cụ với entity.

Ví dụ một Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: API xử lý giao dịch thanh toán
  annotations:
    github.com/project-slug: acme/payments-api
    sonarqube.org/project-key: payments-platform/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
~~~

Mỗi annotation phải theo đúng hợp đồng của plugin. Không tự đặt tên annotation theo suy đoán vì plugin chỉ đọc key mà nó được thiết kế để hỗ trợ.

### 3.2. Frontend và backend có trách nhiệm khác nhau

Frontend plugin hiển thị card, tab, page hoặc dashboard. Backend plugin có thể giữ credential, gọi API công cụ và chuẩn hóa dữ liệu. Một số tích hợp dùng OAuth/SCM auth của người dùng ngay trên frontend; số khác dùng service credential phía backend.

Không chuyển token backend vào Catalog annotation, query string, frontend bundle hoặc source code. Annotation chỉ nên chứa identifier không nhạy cảm như project key, repository slug hoặc resource ID.

## 4. Tích hợp chất lượng mã với SonarQube

SonarQube và SonarCloud phân tích mã nguồn, sau đó cung cấp số liệu như bugs, vulnerabilities, code smells, coverage và technical debt. Backstage SonarQube plugin hiển thị code statistics của project liên kết với Component.

Trong community plugin hiện hành, các package thường dùng là:

- @backstage-community/plugin-sonarqube: frontend UI.
- @backstage-community/plugin-sonarqube-react: helpers và entity predicates.
- @backstage-community/plugin-sonarqube-backend: backend API integration.

Đây là plugin cộng đồng. Hãy xác minh phiên bản package và hướng dẫn tương thích với Backstage release của ứng dụng.

### 4.1. Cài frontend packages

Từ thư mục gốc Backstage:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-sonarqube @backstage-community/plugin-sonarqube-react
~~~

Plugin có thể cung cấp EntitySonarQubeCard để hiển thị trên trang Component. Ví dụ với EntityPage kiểu legacy:

~~~tsx
import { EntitySonarQubeCard } from '@backstage-community/plugin-sonarqube';
import { isSonarQubeAvailable } from '@backstage-community/plugin-sonarqube-react';
import { EntitySwitch } from '@backstage/plugin-catalog-react';

const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <Grid item md={6}>
      <EntityAboutCard variant="gridItem" />
    </Grid>
    <EntitySwitch>
      <EntitySwitch.Case if={isSonarQubeAvailable}>
        <Grid item md={6}>
          <EntitySonarQubeCard variant="gridItem" />
        </Grid>
      </EntitySwitch.Case>
    </EntitySwitch>
  </Grid>
);
~~~

EntitySwitch chỉ hiển thị card khi entity có dữ liệu/annotation mà plugin cần. Điều này giúp các Component không được phân tích SonarQube không xuất hiện một card trống.

### 4.2. Cài và đăng ký backend module

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-sonarqube-backend
~~~

Với backend system mới:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage-community/plugin-sonarqube-backend'));

backend.start();
~~~

Nếu backend đang dùng hệ thống cũ, hãy làm theo hướng dẫn backend của đúng package version. Không trộn cách đăng ký module mới với cấu hình plugin legacy.

### 4.3. Cấu hình SonarQube instance

Ví dụ cấu hình một instance:

~~~yaml
sonarqube:
  baseUrl: https://sonarqube.example.internal
  apiKey: ${SONARQUBE_API_KEY}
  authType: Bearer
~~~

Backend module hỗ trợ authType Basic hoặc Bearer; tài liệu plugin ghi Basic là mặc định, vì vậy hãy khai báo rõ Bearer nếu token của instance yêu cầu.

Token nên được lưu trong secret manager hoặc biến môi trường của backend. Không đặt API key trong catalog-info.yaml hoặc frontend config.

Nếu dùng nhiều instance, có thể cấu hình danh sách instances có tên:

~~~yaml
sonarqube:
  instances:
    - name: default
      baseUrl: https://sonarqube.example.internal
      apiKey: ${SONARQUBE_DEFAULT_TOKEN}
      authType: Bearer
    - name: cloud
      baseUrl: https://sonarcloud.io
      apiKey: ${SONARCLOUD_TOKEN}
      authType: Bearer
~~~

Tên instance trong annotation sẽ giúp chọn đúng cấu hình.

### 4.4. Liên kết Component với project key

Thêm annotation vào catalog-info.yaml của repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    sonarqube.org/project-key: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Giá trị phải là project key của SonarQube/SonarCloud, không phải tên hiển thị của project.

Nếu dùng nhiều instance:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: cloud/payments-api
~~~

Trong ví dụ này, cloud là instance name và payments-api là project key. Phần instance prefix có thể bỏ qua để dùng instance mặc định.

### 4.5. Đọc số liệu theo đúng ngữ cảnh

SonarQube card có thể hiển thị quality metrics và technical debt. Technical debt được trình bày dưới dạng thời lượng; nếu instance dùng số giờ làm việc trong ngày khác mặc định, cần đồng bộ cấu hình hiển thị để số liệu không lệch với SonarQube.

Không diễn giải một metric đơn lẻ thành kết luận toàn diện về chất lượng. Ví dụ coverage cao không đồng nghĩa code không có bug; số code smells thấp không chứng minh hệ thống đáp ứng mọi yêu cầu vận hành.

Một quality gate thất bại nên dẫn tới việc xem chi tiết trong SonarQube và tạo công việc remediation có owner, deadline và mức ưu tiên.

## 5. Tích hợp phát hiện bảo mật với Security Insights

Security Insights của Roadie đưa GitHub security findings vào trang Component, gồm code scanning alerts và Dependabot alerts. Plugin hỗ trợ bảng cảnh báo, tìm kiếm/lọc, severity và liên kết về GitHub để xử lý chi tiết.

Package hiện hành trong hướng dẫn Roadie:

~~~bash
yarn --cwd packages/app add @roadiehq/backstage-plugin-security-insights
~~~

Plugin này dùng GitHub sign-in và SCM auth của Backstage để gọi dữ liệu theo phiên người dùng.

### 5.1. Cấu hình SCM authentication

Trong app APIs:

~~~ts
import { ScmAuth } from '@backstage/integration-react';

export const apis = [
  // Các API factory hiện có của ứng dụng
  ScmAuth.createDefaultApiFactory(),
];
~~~

Ứng dụng cần bật GitHub auth provider và cho phép người dùng đăng nhập bằng danh tính có quyền xem repository/security alerts tương ứng.

### 5.2. Thêm tab Security Insights và Dependabot

Với EntityPage kiểu legacy, có thể thêm nội dung plugin vào EntityLayout:

~~~tsx
import {
  EntitySecurityInsightsContent,
  EntityGithubDependabotContent,
  isSecurityInsightsAvailable,
} from '@roadiehq/backstage-plugin-security-insights';

<EntityLayout.Route
  path="/security-insights"
  title="Security Insights"
  if={isSecurityInsightsAvailable}
>
  <EntitySecurityInsightsContent />
</EntityLayout.Route>

<EntityLayout.Route
  path="/dependabot"
  title="Dependabot"
  if={isSecurityInsightsAvailable}
>
  <EntityGithubDependabotContent />
</EntityLayout.Route>
~~~

Guard isSecurityInsightsAvailable giúp ẩn tab nếu entity chưa có thông tin repository phù hợp. Plugin sử dụng repository location từ entity; entity được ingest từ GitHub thường có managed-by location annotation do Catalog tạo.

### 5.3. Điều kiện dữ liệu và license

Security Insights gọi GitHub Security API. Code scanning cần tính năng GitHub Advanced Security được bật cho repository. Theo hướng dẫn plugin, code scanning cho repository private cần license Advanced Security phù hợp; không giả định chỉ cần cài Backstage plugin là có toàn bộ dữ liệu.

Nếu tổ chức chỉ muốn hiển thị Dependabot, cần xác minh phần đó được cấu hình và cấp quyền riêng. Các tab có thể được bật/ẩn theo nhu cầu và khả năng của GitHub organization.

### 5.4. Phân biệt service token và user token

Security Insights sử dụng GitHub sign-in của người dùng. Đây là mô hình khác với SonarQube backend dùng API key của service account.

Ưu điểm là dữ liệu được đọc theo quyền của người đang đăng nhập. Nhược điểm là người dùng cần quyền GitHub tương ứng và dữ liệu có thể khác nhau giữa hai user.

Không tự thay mô hình này bằng token quản trị dùng chung nếu plugin không được thiết kế cho cách đó. Việc dùng token quá rộng có thể khiến người dùng nhìn thấy thông tin mà họ không được phép xem trực tiếp trên GitHub.

### 5.5. Các lựa chọn bảo mật khác

Tùy hệ thống đang dùng, Plugin Directory còn có các tích hợp như Snyk, Dependency-Track, Sysdig, Wiz hoặc Advanced Cluster Security. Chọn một nguồn phù hợp với quy trình AppSec hiện có và tránh đưa cùng một finding từ nhiều scanner vào một màn hình mà không có cách phân biệt nguồn, trạng thái và mức độ ưu tiên.

Một vulnerability có thể xuất hiện ở dependency scanner, container scanner và code scanner. Hãy giữ ID/source link của finding để owner biết nơi xử lý và tránh đếm trùng.

## 6. Tích hợp chi phí với Cost Insights

Cost Insights giúp developer xem chi phí cloud theo ngữ cảnh team và Catalog entities, theo dõi trend, so sánh với business metrics và nhận khuyến nghị tiết kiệm.

Package hiện hành trong Backstage Community Plugins:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-cost-insights
~~~

Khác với SonarQube và Security Insights, Cost Insights yêu cầu tổ chức cung cấp dữ liệu qua một client triển khai interface CostInsightsApi. Chỉ cài frontend package không tự động kết nối AWS, Azure, GCP hoặc hệ thống billing.

### 6.1. Kiến trúc dữ liệu chi phí

~~~mermaid
flowchart LR
    BILL["Cloud billing exports<br/>AWS / Azure / GCP"] --> ETL["ETL / Cost allocation"]
    ETL --> MAP["Map project/resource<br/>to Catalog Group or Entity"]
    MAP --> CLIENT["CostInsightsApi client"]
    CLIENT --> CI["Cost Insights UI"]
    CI --> TEAM["Team xem trend và action items"]
~~~

Nguồn billing có thể được xuất từ cloud provider, tổng hợp qua data warehouse hoặc cung cấp bởi FinOps platform. Cost Insights client chuyển dữ liệu đó thành mô hình mà UI hiểu.

### 6.2. Tạo CostInsightsApi client

README của plugin yêu cầu tạo client implement CostInsightsApi. Có thể bắt đầu bằng ví dụ mock client để dựng UI, sau đó thay bằng adapter đọc dữ liệu billing thật.

~~~ts
import { CostInsightsApi } from '@backstage-community/plugin-cost-insights';

export class CompanyCostInsightsClient implements CostInsightsApi {
  // Implement các method bắt buộc theo interface
  // của phiên bản plugin đang được cài.
  // Đọc dữ liệu từ billing API hoặc data warehouse.
}
~~~

Không tự đoán tên method theo một phiên bản README cũ. Hãy mở type definition của package đã cài để triển khai đúng interface hiện tại.

Đăng ký client bằng API factory:

~~~ts
import { createApiFactory } from '@backstage/core-plugin-api';
import { costInsightsApiRef } from '@backstage-community/plugin-cost-insights';
import { CompanyCostInsightsClient } from './CostInsightsClient';

export const apis = [
  createApiFactory({
    api: costInsightsApiRef,
    deps: {},
    factory: () => new CompanyCostInsightsClient(),
  }),
];
~~~

Trong client thực tế, cần xác định dữ liệu theo Group/owner và khoảng thời gian, chuẩn hóa currency, xử lý thiếu dữ liệu và không trả số liệu của một team cho người không có quyền.

### 6.3. Cấu hình Cost Insights

Ví dụ:

~~~yaml
costInsights:
  engineerCost: 180000
  products:
    compute:
      name: Compute
    database:
      name: Database
    storage:
      name: Storage
  metrics:
    dailyActiveUsers:
      name: Daily active users
      default: true
    transactions:
      name: Transactions
~~~

engineerCost là cấu hình bắt buộc theo README hiện hành và biểu diễn chi phí trung bình hằng năm của một engineer, gồm benefits theo quy ước dữ liệu của tổ chức.

products và metrics là tùy chọn. Product key dùng camelCase; mỗi product cần tên hiển thị. Metric cho phép so sánh chi phí với business metric như daily active users hoặc số transaction.

Không dùng số engineer cost mẫu như một con số tài chính thật. Finance/FinOps phải thống nhất currency, thời gian, overhead và cách phân bổ trước khi hiển thị dữ liệu.

### 6.4. Hiển thị Cost Insights page

Với frontend system mới, plugin cung cấp page và nav extensions; nếu bật feature discovery, package có thể được tự động phát hiện theo cấu hình app.

Với app legacy, thêm CostInsightsPage vào route:

~~~tsx
import { CostInsightsPage } from '@backstage-community/plugin-cost-insights';

<FlatRoutes>
  {/* Các route hiện có */}
  <Route
    path="/cost-insights"
    element={<CostInsightsPage />}
  />
</FlatRoutes>
~~~

Đưa route vào navigation theo cấu trúc sidebar hiện tại. Đối với frontend system mới, kiểm tra extensions của plugin thay vì thêm route legacy vào app mới.

### 6.5. Action items và cảnh báo chi phí

CostInsightsApi có thể trả về alerts hoặc recommendations thông qua getAlerts. Có thể dùng các alert có sẵn hoặc viết alert riêng cho chính sách công ty, chẳng hạn:

- Chi phí project tăng mạnh so với 30 ngày trước.
- Resource không có owner hoặc cost center.
- Mức tiêu thụ tăng nhưng business metric không tăng tương ứng.
- Một migration có khả năng giảm chi phí.
- Dữ liệu billing chưa được gắn nhãn đầy đủ.

Alert cần có thời gian, nguồn, nhóm chịu trách nhiệm và hành động gợi ý. Tránh đưa ra kết luận tiết kiệm chi phí khi chưa xác định nguyên nhân và tác động tới reliability/performance.

## 7. Cài plugin theo frontend system của Backstage

Backstage hiện có frontend system mới và các ứng dụng legacy. Cách cài plugin phụ thuộc app đang dùng.

### 7.1. Frontend system mới

Thông thường, frontend plugin được thêm vào dependencies của packages/app. Nếu app bật feature discovery bằng:

~~~yaml
app:
  packages: all
~~~

plugin tương thích sẽ được tự động phát hiện và cài đặt. Một số plugin bên thứ ba chưa hỗ trợ frontend system mới; khi đó cần kiểm tra hướng dẫn tương thích hoặc conversion utility trước khi sử dụng.

### 7.2. Frontend system legacy

Ứng dụng legacy thường cần:

- Cài package vào packages/app.
- Import plugin/API factory.
- Thêm component vào EntityPage hoặc route.
- Cập nhật navigation nếu plugin có page độc lập.
- Kiểm tra route và card không trùng với extension khác.

Không trộn cú pháp app.extensions của frontend system mới với EntityLayout.Route của app legacy trong cùng một cấu hình.

### 7.3. Backend plugin

Nếu plugin có backend package, cài package vào packages/backend và đăng ký module theo backend system hiện tại. Kiểm tra README của đúng package vì không phải mọi plugin đều cần backend riêng.

Các giá trị như API key, base URL nội bộ, client credential và service account token phải ở backend config/secret store. Frontend chỉ nhận dữ liệu đã được backend cho phép trả về.

## 8. Liên kết dữ liệu với Software Catalog

Một tích hợp hữu ích phải trả lời được "dữ liệu này thuộc Component nào?" Nếu không có mapping, developer phải tìm project trong công cụ gốc rồi tự đối chiếu với Catalog.

### 8.1. Dùng annotation khi plugin yêu cầu

Ví dụ:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payments-platform/payments-api
    github.com/project-slug: acme/payments-api
~~~

Project key và repository slug là identifier không bí mật. Không đặt token hoặc password trong annotation.

### 8.2. Dùng entity relation và owner

Catalog entity có owner, system, domain và relation. Dữ liệu chi phí hoặc quality có thể được tổng hợp theo các nhóm này nếu adapter có mapping phù hợp.

Ví dụ:

- SonarQube project key map tới Component.
- GitHub repository map tới Component qua source location hoặc project-slug annotation.
- Cost center hoặc cloud project map tới Group/System/Component qua mapping table trong FinOps client.

Đừng suy luận owner từ tên repository nếu có thể lấy từ Catalog. Catalog là nơi quản lý ownership; công cụ bên ngoài là nơi quản lý finding/metrics.

### 8.3. Xử lý Component chưa có mapping

Nếu plugin không tìm được project key hoặc repository:

- Hiển thị trạng thái thiếu annotation/mapping.
- Hướng dẫn owner bổ sung identifier.
- Không gán dữ liệu của project gần giống theo tên.
- Theo dõi tỷ lệ Component chưa liên kết để cải thiện onboarding.

Một mapping sai nguy hiểm hơn một mapping còn thiếu vì nó có thể hiển thị vulnerability hoặc chi phí của service khác.

## 9. Quản lý credential và quyền truy cập

Các tích hợp chất lượng, bảo mật và chi phí thường chứa dữ liệu nội bộ. Hãy thiết kế quyền truy cập ngay từ đầu.

### 9.1. Credential tối thiểu

| Tích hợp | Credential thường dùng | Nguyên tắc |
| --- | --- | --- |
| SonarQube backend | API token của service account | Chỉ quyền đọc project metrics cần thiết |
| Security Insights | GitHub OAuth/SCM auth của user | Dữ liệu tuân theo quyền GitHub của người đăng nhập |
| Cost Insights | Backend billing adapter/API credential | Chỉ đọc dữ liệu cost được phép; phân quyền theo team/cost center |

Không dùng token quản trị chung nếu plugin chỉ cần quyền đọc. Không đưa credential vào frontend bundle, catalog-info.yaml, Scaffolder output hoặc log.

### 9.2. Không dựa vào việc ẩn tab để bảo mật dữ liệu

Ẩn entity tab chỉ là hành vi giao diện. Nếu backend endpoint vẫn trả dữ liệu cho mọi user, dữ liệu vẫn có thể bị truy cập trực tiếp.

Cần kiểm tra:

- Backend endpoint có xác thực không?
- Có permission policy hoặc authorization phù hợp không?
- Client có lọc dữ liệu theo user/group không?
- Service token có thể đọc dữ liệu rộng hơn quyền của người dùng không?
- Search index hoặc cache có lưu nội dung nhạy cảm không?
- Error message có chứa token hoặc URL có credential không?

### 9.3. Cost data cần phân quyền riêng

Cloud cost thường là dữ liệu nhạy cảm với tài chính và chiến lược. Có thể chỉ cho Group owner xem chi phí của team, còn Platform/FinOps xem toàn bộ tổ chức.

CostInsightsApi client cần áp dụng access control ở backend/data source nếu dữ liệu được truy cập qua server. Nếu client gọi API từ frontend, cần xác minh API nguồn đã thực hiện authorization cho user hiện tại.

## 10. Đưa kết quả tích hợp vào quy trình hành động

Một widget chỉ hiển thị số liệu không tự cải thiện chất lượng phần mềm. Cần kết nối kết quả với owner và workflow.

| Kết quả | Hành động gợi ý | Chủ sở hữu |
| --- | --- | --- |
| SonarQube quality gate fail | Mở project report, tạo remediation issue, theo dõi quality gate | Component owner |
| Code scanning alert critical | Xác minh finding, đánh giá exploitability và tạo security fix | Service owner / AppSec |
| Dependabot update cần xử lý | Review dependency update và chạy test | Repository owner |
| Cost tăng bất thường | Phân tích resource, traffic và billing labels | Service owner / FinOps |
| Cost allocation thiếu owner | Bổ sung tag/cost center và Catalog mapping | Platform / Finance |
| Dữ liệu cũ hoặc không đồng bộ | Kiểm tra connector, token và lịch ingest | Integration owner |

Nếu có Scaffolder actions hoặc issue-management plugin, có thể mở remediation task từ finding. Nhưng phải kiểm tra quyền và xác nhận hành động trước khi tự động sửa repository, dependency hoặc hạ tầng.

## 11. Kiểm thử tích hợp trước production

### 11.1. Kiểm thử kết nối

- Backend truy cập được host nguồn.
- TLS certificate hợp lệ.
- Token có quyền đọc cần thiết.
- API response phù hợp schema mong đợi.
- Rate limit và timeout được xử lý.
- Không ghi token hoặc dữ liệu nhạy cảm vào log.

### 11.2. Kiểm thử entity mapping

Tạo một Component sandbox có project key/repository mapping đã biết. So sánh dữ liệu hiển thị trong Backstage với công cụ gốc.

Kiểm tra thêm trường hợp:

- Thiếu annotation.
- Project key không tồn tại.
- Repository đã archive.
- Component được chuyển owner.
- Hai entity vô tình dùng cùng identifier.
- Entity có namespace khác default.

### 11.3. Kiểm thử quyền

Dùng ít nhất hai danh tính:

- User được phép xem project/finding/cost center.
- User không được phép xem dữ liệu đó.

Xác minh API và UI đều tuân thủ quyền. Đừng chỉ kiểm tra bằng tài khoản administrator.

### 11.4. Kiểm thử độ mới dữ liệu

Hiển thị timestamp hoặc thời điểm cập nhật gần nhất nếu plugin hỗ trợ. So sánh với thời điểm dữ liệu được cập nhật ở công cụ gốc.

Nếu dữ liệu được cache, ghi rõ cache TTL và cách refresh. Với Cost Insights, xác minh kỳ billing đã hoàn tất hay vẫn là số liệu tạm tính.

### 11.5. Kiểm thử lỗi và khả năng phục hồi

Thử các trường hợp:

- Token hết hạn.
- API nguồn trả 429 hoặc 5xx.
- Project bị xóa hoặc đổi key.
- Billing export chưa đến.
- Backend plugin restart.
- Frontend không tải được card.
- Mapping Catalog bị thiếu.

Tích hợp nên hiển thị lỗi có thể hiểu và có đường dẫn tới nguồn xử lý. Không làm toàn bộ trang Catalog thất bại chỉ vì một công cụ ngoài tạm ngừng.

## 12. Vận hành và đo hiệu quả

Theo dõi mỗi tích hợp bằng các chỉ số phù hợp:

| Nhóm | Chỉ số vận hành |
| --- | --- |
| Chất lượng | Tỷ lệ Component có SonarQube mapping, quality gate status, thời điểm phân tích gần nhất |
| Bảo mật | Số finding theo severity, tuổi finding, tỷ lệ remediation, số repo chưa bật scanning |
| Chi phí | Daily/monthly cost, allocation coverage, untagged spend, anomaly count |
| Connector | API latency, error rate, token expiry, rate limit, cache age |
| Catalog mapping | Entity thiếu annotation, mapping sai, owner chưa xác định |

Không biến số lượng cảnh báo thành mục tiêu duy nhất. Một team có nhiều finding được phát hiện có thể đang cải thiện coverage của scanner. Hãy theo dõi thêm thời gian xử lý, mức độ nghiêm trọng, tuổi finding và tỷ lệ false positive.

### 12.1. Data freshness

Chất lượng tích hợp phụ thuộc vào độ mới của dữ liệu:

- SonarQube metrics thay đổi sau lần analysis mới.
- Security alerts thay đổi khi GitHub scan/dependency update hoàn tất.
- Cost data có thể trễ do chu kỳ billing/export.
- Catalog mapping thay đổi khi entity metadata được cập nhật.

Nếu một widget hiển thị số liệu cũ, cần chỉ rõ lần cập nhật gần nhất để developer không nhầm dữ liệu stale với trạng thái hiện tại.

### 12.2. Nâng cấp plugin

Trước khi nâng cấp:

1. Kiểm tra release notes và peer dependencies.
2. Kiểm tra tương thích với phiên bản Backstage.
3. Xác minh frontend system support.
4. Kiểm tra thay đổi API, annotation và config schema.
5. Chạy build/typecheck và integration tests.
6. Thử trong môi trường staging.
7. Có kế hoạch rollback nếu plugin làm lỗi EntityPage hoặc backend startup.

Plugin cộng đồng có thể thay đổi package name, API hoặc trạng thái bảo trì. Ghi lại owner nội bộ chịu trách nhiệm theo dõi dependency.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| SonarQube card không xuất hiện | Thiếu project-key annotation hoặc plugin frontend chưa cài | Kiểm tra annotation và EntitySwitch predicate |
| SonarQube trả 401/403 | API key sai hoặc thiếu quyền đọc | Kiểm tra backend secret, authType và service account |
| SonarQube không tìm thấy project | Dùng project name thay project key | Lấy project key từ SonarQube project settings |
| Sai SonarQube instance | Annotation thiếu hoặc sai instance prefix | Đối chiếu instance name với config |
| Security Insights tab trống | Entity không map được GitHub repository hoặc user chưa đăng nhập | Kiểm tra source location, GitHub auth và quyền repo |
| Không thấy code scanning alerts | GitHub Advanced Security chưa bật hoặc không đủ quyền/license | Kiểm tra repository security settings |
| Dependabot không có dữ liệu | Không có alert hoặc quyền đọc dependency alerts thiếu | Kiểm tra GitHub repository và user permission |
| Cost Insights không mở | Thiếu CostInsightsApi client hoặc route/extension chưa đăng ký | Kiểm tra API factory và frontend setup |
| Cost Insights báo thiếu engineerCost | Cấu hình bắt buộc chưa có | Thêm engineerCost theo quy ước Finance |
| Cost data không khớp team | Billing project chưa map đúng Catalog Group/Entity | Kiểm tra mapping table và owner |
| Cost data cũ | Billing export hoặc ETL chưa hoàn tất | Kiểm tra ingestion timestamp và lịch cập nhật |
| Plugin không tương thích frontend | Package chưa hỗ trợ frontend system hiện tại | Dùng hướng dẫn tương thích hoặc chọn plugin khác |
| Backend không khởi động | Module/package/config sai | Kiểm tra dependency, backend registration và schema config |
| Một user thấy dữ liệu user khác không thấy | Tích hợp dùng user-scoped auth hoặc policy khác nhau | Kiểm tra identity và quyền tại nguồn |
| Trang Catalog tải chậm | Plugin gọi API đồng bộ hoặc không cache hợp lý | Kiểm tra latency, timeout và backend cache |

### 13.1. Phân biệt lỗi mapping và lỗi nguồn

Nếu card không hiển thị, kiểm tra mapping trước:

1. Entity có annotation/repository location cần thiết không?
2. Identifier có đúng project/repository không?
3. Entity kind có nằm trong predicate của card không?
4. Backend/frontend plugin có được đăng ký không?

Nếu mapping đúng, kiểm tra credential, endpoint, API quota và log. Không xoay token liên tục khi nguyên nhân thực tế là project key sai.

### 13.2. Xử lý khi nguồn dữ liệu ngừng hoạt động

Plugin bên ngoài không nên làm mất khả năng sử dụng Catalog. Dùng timeout, cache hoặc trạng thái lỗi phù hợp. Nếu card không thể tải, hiển thị thông báo và link tới hệ thống gốc khi có thể.

Với dữ liệu security/cost, không hiển thị số liệu cũ như thể vừa được cập nhật. Hãy thể hiện timestamp hoặc trạng thái stale để owner biết cần xác minh.

## 14. Bài tập thực hành cho DEVOPS_BACKSTAGE

Team Platform muốn bổ sung ba loại thông tin cho Component payments-api:

- Chất lượng mã từ SonarQube.
- Vulnerability từ GitHub Security/Dependabot.
- Chi phí cloud theo team Payments.

Hãy thiết kế và triển khai một tích hợp thử nghiệm:

1. Chọn plugin cho từng nhu cầu và xác minh package còn được duy trì.
2. Cài SonarQube frontend/backend packages và cấu hình instance staging.
3. Thêm sonarqube.org/project-key vào Component descriptor.
4. Cài Security Insights và bật GitHub SCM auth.
5. Xác minh repository có code scanning/Dependabot data và user có quyền đọc.
6. Tạo CostInsightsApi client dùng dữ liệu billing giả lập.
7. Cấu hình engineerCost, products và metrics.
8. Thêm các card/tab/page phù hợp với frontend system hiện tại.
9. Kiểm tra hai Component: một có mapping hợp lệ và một thiếu mapping.
10. Kiểm thử bằng user có quyền và user không có quyền.
11. So sánh số liệu Backstage với hệ thống nguồn.
12. Thêm timestamp và cách xử lý khi nguồn không truy cập được.
13. Định nghĩa owner và hành động tiếp theo cho quality gate fail, critical vulnerability và cost anomaly.

**Gợi ý đối chiếu:**

- SonarQube project key là identifier, không phải project display name.
- Security Insights sử dụng GitHub sign-in/SCM auth và quyền của người dùng.
- GitHub code scanning phụ thuộc tính năng Advanced Security và cấu hình repository.
- Cost Insights cần CostInsightsApi client; plugin không tự ingest mọi cloud billing source.
- Catalog owner giúp xác định nhóm xử lý, không thay thế authorization ở công cụ gốc.
- Thử nghiệm với dữ liệu staging/mock trước khi dùng token production.

## 15. Checklist production

- [ ] Có câu hỏi nghiệp vụ rõ ràng cho mỗi tích hợp.
- [ ] Plugin được chọn tương thích phiên bản Backstage và frontend system.
- [ ] Đã kiểm tra license, changelog, dependency và tình trạng bảo trì.
- [ ] Có owner nội bộ chịu trách nhiệm cho plugin và connector.
- [ ] Nguồn dữ liệu là source of truth đã được xác định.
- [ ] Catalog annotation/identifier map đúng entity.
- [ ] Credential có quyền tối thiểu và được lưu an toàn.
- [ ] Không đưa token vào annotation, frontend bundle hoặc log.
- [ ] Quyền xem dữ liệu tuân theo user/group policy.
- [ ] Dữ liệu có timestamp hoặc chính sách freshness rõ ràng.
- [ ] Có timeout, cache và xử lý lỗi nguồn.
- [ ] Thiếu mapping được hiển thị rõ, không tự ghép theo tên gần giống.
- [ ] Có kiểm thử bằng user có quyền và không có quyền.
- [ ] Số liệu được đối chiếu với công cụ gốc.
- [ ] Finding/cost anomaly có owner và hành động tiếp theo.
- [ ] Có quy trình nâng cấp và rollback plugin.
- [ ] Không để một plugin ngoài làm hỏng toàn bộ Catalog page.

## 16. Ghi nhớ

- Chỉ tích hợp chất lượng, bảo mật hoặc chi phí khi có câu hỏi nghiệp vụ và hành động tiếp theo rõ ràng.
- Plugin Directory giúp khám phá lựa chọn, nhưng cần tự đánh giá bảo trì, license, bảo mật và khả năng tương thích.
- SonarQube plugin liên kết Component qua sonarqube.org/project-key và có thể dùng backend API key.
- Security Insights hiển thị GitHub code scanning/Dependabot findings và dùng SCM auth của người đăng nhập.
- Code scanning cần GitHub Advanced Security được bật và quyền phù hợp.
- Cost Insights cần CostInsightsApi client kết nối dữ liệu billing; engineerCost là cấu hình bắt buộc.
- Annotation là identifier, không phải nơi lưu credential.
- Catalog owner hỗ trợ ownership và routing remediation, không cấp quyền runtime.
- Kiểm tra quyền dữ liệu ở backend/API, không chỉ ẩn tab trên frontend.
- Luôn theo dõi mapping, data freshness, lỗi connector và owner của finding.
- Tích hợp tốt phải giúp developer hiểu kết quả và biết bước tiếp theo.

## Tài liệu tham khảo

1. [Backstage — Plugin Directory](https://backstage.io/plugins/) — khám phá plugin theo nhóm Code Quality, Security, FinOps và các lĩnh vực khác; lưu ý plugin cộng đồng cần được đánh giá riêng.
2. [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — cài frontend plugin và feature discovery.
3. [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/) — cách thêm plugin, kiểm tra feature discovery và cấu hình extension.
4. [Backstage Community — SonarQube Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube) — package frontend, EntitySonarQubeCard và annotation project key.
5. [Backstage Community — SonarQube Backend](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube-backend) — backend module, baseUrl, apiKey, authType và multi-instance config.
6. [Backstage Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — annotation sonarqube.org/project-key.
7. [Roadie — Security Insights Plugin](https://roadie.io/backstage/plugins/security-insights/) — GitHub code scanning, Dependabot, SCM auth và entity page setup.
8. [Backstage Community — Cost Insights](https://github.com/backstage/community-plugins/tree/main/workspaces/cost-insights/plugins/cost-insights) — CostInsightsApi client, engineerCost, products, metrics, page và alerts.
9. [Backstage Plugin Directory — Security and FinOps](https://backstage.io/plugins/) — các lựa chọn bảo mật và chi phí khác để đánh giá theo hệ thống nguồn.
10. [GitHub — About code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning) — khái niệm và điều kiện sử dụng GitHub code scanning.
11. [GitHub — About Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/about-dependabot-alerts) — cảnh báo dependency vulnerability và cách xử lý.
