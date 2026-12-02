# Gắn đội sở hữu, repository, tài liệu và thông tin trực

Khi một service có lỗi hoặc độ trễ tăng, người điều tra cần nhanh chóng biết ai chịu trách nhiệm, code nằm ở đâu, hướng dẫn xử lý nào còn đúng và phải liên hệ người trực qua đường nào. Catalog hữu ích khi nối được những thông tin đó với đúng service đang quan sát.

Bài học thuộc chương **Catalog và thay đổi**, hướng dẫn bổ sung ownership, repository, tài liệu và thông tin trực cho entity trong Datadog Catalog. Các service, đội, địa chỉ và URL dưới đây là tự dựng cho lab; URL `example.com` là placeholder, không phải tài nguyên đã được kiểm tra. Bài viết không tự sửa Catalog, kết nối repository, tạo lịch trực hoặc gửi Page thật.

## 1. Thiết kế Catalog theo câu hỏi của người vận hành

Một entry nên giúp trả lời bốn nhóm câu hỏi:

| Thông tin | Câu hỏi cần trả lời | Giá trị khi xử lý sự cố |
|---|---|---|
| Owner | Đội nào chịu trách nhiệm về service? | Tìm nơi tiếp nhận và quyết định thay đổi |
| Repository | Code/config liên quan nằm ở đâu? | Tìm component, lịch sử và người duy trì |
| Tài liệu | Service hoạt động thế nào, điều tra từ đâu? | Hiểu kiến trúc, runbook và bước xác minh |
| Thông tin trực | Ai/đội nào phản hồi lúc này và bằng cơ chế nào? | Nối điều tra với tiếp nhận công việc |

Catalog tập trung ownership và các tham chiếu vận hành cùng context observability; xem [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/software_catalog/).

Có thể hình dung các liên kết như sau:

```mermaid
flowchart TD
    S[Entity service] --> T[Đội sở hữu]
    S --> R[Repository và vị trí code]
    S --> D[Tài liệu và runbook]
    S --> O[Thông tin trực và đường tiếp nhận]
    S --> M[Context metrics, logs, traces]
```

Sơ đồ mô tả quan hệ thông tin, không khẳng định mọi mũi tên đã được cấu hình hoặc có quyền truy cập. Một URL có mặt mới chứng minh metadata có tham chiếu; cần kiểm tra nội dung, quyền và khả năng sử dụng thực.

Mục tiêu không phải thêm càng nhiều link càng tốt. Chọn các điểm vào rõ, có owner duy trì và giúp người mới tới đúng chỗ trong lúc cần xử lý.

## 2. Xác định đúng entity trước khi gắn thông tin

Owner đúng trên một entity sai vẫn khiến quá trình điều tra lệch hướng. Trước khi sửa metadata, xác định organization/site, kind, tên entity và service thực đang phát telemetry.

Để tự động liên kết entity với telemetry, Datadog yêu cầu tên trong definition khớp chính xác primary identifier của dữ liệu; với đa số service, đó là tag `service`. Xem [Set Up Catalog — Create entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/#create-entities).

Ví dụ lab:

```text
Kind: service
Entity name: checkout-lab
Telemetry service tag được xác nhận: checkout-lab
Đội sở hữu dự kiến: checkout-operations-lab
```

Nếu telemetry đang dùng `checkout-api` mà definition tạo `checkout-lab`, không nên giả định hai entry tự hợp nhất vì description tương tự. Đối chiếu nguồn dữ liệu và quyết định danh tính service trước.

Tên hiển thị cho con người có thể khác tên định danh. Dùng `displayName` để làm rõ mục đích khi schema hỗ trợ; tránh đổi định danh chỉ để title trông đẹp hơn mà chưa biết tham chiếu khác bị ảnh hưởng thế nào.

Service cũng có thể phục vụ nhiều environment. Xác minh mô hình entity hiện tại trước khi tự thêm hậu tố environment vào tên. Ví dụ trong bài cố ý dùng service riêng cho lab; nó không phải quy tắc mọi tổ chức phải tạo entity tách theo `env`.

## 3. Liên kết owner với Datadog Team thực

Ownership cần dẫn tới một Team có thật, membership và trách nhiệm phù hợp. Theo [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/), có thể mở entity, chọn **Edit in UI**, đặt **Owner**, thêm **Additional owners** nếu cần rồi **Save Entry**. Trong file cấu hình, handle owner phải khớp Team hiện có.

Trước khi gắn `checkout-operations-lab`, xác minh:

- Đây đúng là Team chịu trách nhiệm service, không chỉ có tên gần giống.
- Team có người quản lý/membership còn phù hợp.
- Đội biết mục tiêu và đã có cách tiếp nhận công việc liên quan.
- Có đầu mối phối hợp khi vấn đề nằm ở platform hoặc dependency.

Ưu tiên một owner chính chịu trách nhiệm rõ ràng; dùng các owner bổ sung khi có vai trò thực. Ví dụ checkout sở hữu behavior nghiệp vụ còn platform hỗ trợ hạ tầng thu thập. Không thêm tất cả đội để tránh phải xác định ai quyết định cuối cùng.

Tên người tạo entry hoặc người commit file không tự là owner vận hành lâu dài. Khi người đó rời nhóm, service vẫn cần đội duy trì và đường liên hệ hoạt động.

Tag tự do `team:...` và liên kết owner tới Team không nên bị coi là tương đương chỉ vì chữ giống nhau. Kiểm tra UI có nhận đúng Team và hiển thị quan hệ mong muốn, thay vì chỉ nhìn chuỗi trong YAML.

## 4. Phân biệt owner, contact và người đang trực

Ba khái niệm có thể liên quan nhưng trả lời câu hỏi khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| Owner chính | Đội chịu trách nhiệm về service và metadata |
| Contact | Kênh liên lạc hoặc địa chỉ tham khảo |
| Additional owner | Đội liên quan với vai trò được mô tả |
| Người/đội đang trực | Đích phản hồi theo lịch và policy tại thời điểm cụ thể |

Một kênh Slack đông thành viên không tự là lịch trực. Một email nhóm có người đọc giờ hành chính không tự đáp ứng nhu cầu khẩn ngoài giờ. Một additional owner có nhãn `operator` cũng không tự tạo escalation policy.

Trong mô hình v3, `metadata.contacts` mô tả contact và `metadata.additionalOwners` mô tả owner bổ sung theo schema. Xem [schema metadata v3 của Datadog](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

Mô tả trách nhiệm có thể viết theo ví dụ lab:

```text
Owner chính: checkout-operations-lab.
Đội phối hợp hạ tầng: platform-lab.
Contact thông thường: email nhóm lab.
Đường khẩn: đội/lịch paging lab đã được cấu hình theo quy trình riêng.
Ngoài phạm vi: paging production không thuộc bài thực hành này.
```

Không ghi tên một người làm thông tin trực cố định nếu đội đang dùng lịch luân phiên. Thông tin động nên dẫn tới nguồn lịch hiện hành, còn Catalog giữ quan hệ service → đội/nguồn trực cần tìm.

## 5. Gắn repository theo đúng component

Repository link nên dẫn tới phần code hoặc cấu hình thực sự liên quan tới service. Một trang tổ chức GitHub chung hoặc một repo đã archive có thể không giúp người trực tìm đúng component.

Với mỗi link, chọn tên có ý nghĩa:

| Link dự kiến | Tên dễ hiểu trong lab |
|---|---|
| Source code | `Source — checkout component` |
| Cấu hình triển khai | `Deployment config — checkout lab` |
| Tài nguyên hạ tầng | `Infrastructure config — checkout lab` |

Nếu một repo chứa nhiều service, link tới thư mục phù hợp thay vì chỉ thư mục gốc. Nếu service có code ở nhiều repo, ghi các nguồn cần thiết và vai trò của chúng, tránh gắn một repo ngẫu nhiên rồi coi mọi thứ đã được ánh xạ.

Repository link trong metadata là điểm vào tham khảo. Datadog Source Code Integration có thiết lập riêng để liên kết telemetry với source và các tính năng code context; xem [Source Code Integration](https://docs.datadoghq.com/source_code/). Dán URL vào Catalog không tự cấp quyền đọc repo hoặc hoàn thành mọi ánh xạ source code.

Một link branch hiện tại giúp tìm code đang duy trì, nhưng không tự chứng minh version đang chạy được build từ branch đó. Khi điều tra release cụ thể, còn cần version/commit hoặc provenance phù hợp của artifact và deployment.

Với repo private, kiểm tra người xử lý có quyền vào phần cần thiết. Không chuyển repo sang public chỉ để làm link từ Catalog mở được.

## 6. Gắn tài liệu theo nhiệm vụ cần làm

Có ít nhất ba loại tài liệu hữu ích nhưng không thay thế nhau:

| Tài liệu | Giúp người đọc |
|---|---|
| Tổng quan/kiến trúc | Hiểu service, dependencies và luồng dữ liệu |
| Runbook | Xác minh triệu chứng, tìm bằng chứng và thực hiện quy trình xử lý phù hợp |
| Hướng dẫn thay đổi/vận hành | Hiểu release, cấu hình, kiểm tra và bàn giao |

Một entry lab có thể chọn vài link quan trọng: kiến trúc, runbook điều tra latency/error và trang quy trình tiếp nhận. Đặt tên thể hiện nội dung thay vì nhiều link cùng tên “Docs”.

Runbook nên nói rõ bước đọc dữ liệu và điều kiện cần kiểm tra trước khi can thiệp. Không biến một link có tên runbook thành chỉ dẫn mặc định restart service hoặc xóa dữ liệu khi chưa biết nguyên nhân.

Khi gắn link, kiểm tra:

- Tài liệu có đúng service/environment và kiến trúc hiện tại không?
- Ai là người duy trì nội dung, và thay đổi service có kéo theo việc cập nhật không?
- Người trực với quyền phù hợp có mở được không?
- Dashboard/query mẫu trong tài liệu có scope và thời gian dễ hiểu không?
- Có nội dung hoặc credential không nên xuất hiện trong tài liệu chung không?

URL hợp lệ về cú pháp chưa chứng minh nội dung còn đúng. Một trang mở được nhưng nói về service đã thay thế vẫn có thể làm mất thời gian trong incident.

## 7. Gắn thông tin trực tới nguồn đang có hiệu lực

Thông tin trực cần trả lời “đội/người nào tiếp nhận lúc này?” và “dùng đường nào?”. Không chỉ lưu một ảnh chụp lịch hoặc tên cá nhân đã từng trực.

Nếu dùng Datadog On-Call, Teams là đơn vị nhận Page và lịch/escalation quyết định thành viên phù hợp. Team đã tồn tại chưa tự có nghĩa đã onboard On-Call; xem [Onboard a Team](https://docs.datadoghq.com/incident_response/on-call/teams/).

Cần đối chiếu các lớp:

| Lớp | Điều cần xác minh |
|---|---|
| Owner service | Entity dẫn tới đúng đội chịu trách nhiệm |
| Nguồn lịch | Lịch thuộc đúng đội/service và còn được quản lý |
| Thời gian | Múi giờ, khoảng trực và người được phân công đúng thời điểm |
| Escalation | Đường chuyển tiếp khi chưa có người nhận trách nhiệm |
| Contact methods | Người trực có cấu hình liên lạc phù hợp |
| Routing từ cảnh báo | Monitor/incident thực sự gửi tới đội hoặc service paging cần thiết |

Một link `On-call — checkout lab` có thể là điểm vào tốt tới nguồn lịch đã chọn, nhưng link không tự tạo lịch, contact method hoặc escalation. Cũng không suy rằng mọi thành viên owner Team đều là người đang trực.

Để gửi Page từ monitor tới Datadog On-Call, dùng cơ chế handle đội đã được cấu hình, như dạng `@oncall-<team-handle>`; xem [Pages — Trigger Pages from monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors). Đây là thao tác routing riêng với việc khai báo Catalog owner.

Ownership có thể được policy/routing đã cấu hình sử dụng. Vì vậy, đổi owner cần xem tác động thực tới đường nhận việc, không coi đó luôn chỉ là thay tên hiển thị. Ngược lại, đừng giả định dán link lịch đã làm mọi monitor tự paging đúng người.

## 8. Phân biệt link tham khảo với integration trực

Một URL ở `metadata.links` giúp người đọc mở tài nguyên. Integration phù hợp có thể giúp Catalog lấy context động từ hệ thống bên ngoài theo kết nối được thiết lập.

Datadog có tích hợp PagerDuty để bổ sung thông tin như ai đang trực và incident liên quan cho service Catalog; việc hiển thị cần thiết lập integration và mapping đúng service bên ngoài. Xem [Internal Developer Portal — Integrations](https://docs.datadoghq.com/internal_developer_portal/integrations/).

Trong schema v3, một mảnh cấu hình PagerDuty có hình dạng:

```yaml
integrations:
  pagerduty:
    serviceURL: https://example.com/pagerduty/service-directory/PLAB
```

URL trên là placeholder để minh họa vị trí field, không phải PagerDuty service đã tồn tại. Khi dùng thật phải thay bằng Service Directory URL của service đúng và có cấu hình kết nối phù hợp. `serviceURL` là tên field v3 theo [schema PagerDuty v3](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/integration_pagerduty.schema.json).

Không đặt API key, integration key hay webhook secret vào `serviceURL`, `contacts` hoặc description. Catalog definition chứa tham chiếu metadata; credential dùng để kết nối hệ thống phải theo cơ chế quản lý integration/secret của môi trường.

Đồng thời tách việc lấy thông tin trực khỏi việc kích hoạt một incident. Chỉ nhìn thấy service PagerDuty trên Catalog chưa chứng minh notification handle của monitor đã được chọn đúng. Kiểm chứng routing theo quy trình của công cụ đang dùng.

Nếu tổ chức dùng một công cụ khác, chọn phương thức được hỗ trợ và schema tương ứng. Không đổi tên field tùy ý hoặc thêm một block integration đoán được chỉ vì tên sản phẩm nghe hợp lý.

## 9. Mẫu entity v3 cho lab

Ví dụ sau tập trung bốn loại thông tin của bài. Các Team phải được thay bằng handle thực đã xác nhận; mọi URL `example.com` và email đều là giá trị giả định, chưa được đăng ký hoặc kiểm tra.

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-lab
  displayName: Checkout Lab
  description: Service checkout dành cho bài thực hành quan sát hệ thống.
  owner: checkout-operations-lab
  additionalOwners:
    - name: platform-lab
      type: operator
  contacts:
    - name: Email đội checkout lab
      type: email
      contact: checkout-lab@example.com
  links:
    - name: Source — checkout component
      type: repo
      url: https://example.com/repos/commerce-platform/tree/main/services/checkout
    - name: Kiến trúc checkout lab
      type: doc
      url: https://example.com/docs/checkout-lab/architecture
    - name: Runbook điều tra checkout lab
      type: runbook
      url: https://example.com/docs/checkout-lab/runbook
    - name: Lịch trực checkout lab
      type: other
      url: https://example.com/oncall/checkout-lab
  tags:
    - service:checkout-lab
    - env:lab
```

Các field `owner`, `additionalOwners`, `contacts` và `links` của ví dụ đặt trong metadata v3. Tham khảo [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) và [schema metadata v3](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

`type: operator` mô tả vai trò additional owner trong ví dụ, không tự cấp quyền hay tạo lịch trực. Link lịch dùng `type: other` để thể hiện một tham chiếu, không giả làm cấu hình paging native.

Không nhất thiết mọi service đều có additional owner. Bỏ phần không cần thiết nếu chỉ có một đội chịu trách nhiệm và không có vai trò bổ sung thực. Ngược lại, khi có nhiều đội, giữ primary owner rõ để người điều tra không phải tự đoán ai tiếp nhận đầu tiên.

File ví dụ chưa được import. Tên `checkout-lab` chỉ đúng khi identity telemetry và mô hình entity của lab đã được xác nhận như phần đầu.

## 10. Không trộn field giữa các phiên bản schema

Datadog còn hỗ trợ các phiên bản definition khác nhau. Trước khi sửa file đang có, đọc phiên bản schema và kiểm tra cơ chế import/site đang dùng. Không bắt buộc nâng schema chỉ để thêm một link nếu môi trường đang quản lý phiên bản khác phù hợp.

Một số khác biệt minh họa giữa v2.2 và v3:

| Thông tin | v2.2 | v3 |
|---|---|---|
| Phiên bản | `schema-version: v2.2` | `apiVersion: v3` |
| Loại entity | Mô hình service của schema | `kind: service` |
| Tên service | `dd-service` | `metadata.name` |
| Owner | `team` | `metadata.owner` |
| Contacts/links | Ở root theo schema | Trong `metadata` |
| PagerDuty service URL | `integrations.pagerduty.service-url` | `integrations.pagerduty.serviceURL` |

Đối chiếu phiên bản và ví dụ chính thức trong [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) và [Migrate Your Service Definitions to v3](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/v3_migration/).

Bảng chỉ nêu các field liên quan bài học, không là hướng dẫn migration toàn bộ entity. Các schema cũ khác cũng có chi tiết riêng; đừng suy cấu trúc PagerDuty của mọi v2.x đều giống v2.2.

Một file parse được YAML chưa chứng minh hợp lệ theo schema hoặc ánh xạ đúng service. Cần cả validation và readback kết quả import khi thực hành được phép.

Trong UI, có thể tìm Team bằng tên/handle và nhìn dạng tham chiếu do giao diện hỗ trợ. Khi viết YAML, theo field/giá trị mà schema và mô hình đội đang dùng yêu cầu; không chép tùy tiện prefix hiển thị vào một trường chỉ vì thấy chuỗi đó trong một màn hình khác.

## 11. Monorepo cần phân biệt repo link với code mapping

Nếu `commerce-platform` chứa nhiều service, repo link giúp người đọc mở thư mục. Khi cần ánh xạ đường dẫn code tới service cho tính năng hỗ trợ, v3 có `datadog.codeLocations` với repository URL và các glob path.

Mảnh minh họa bổ sung cho entity lab:

```yaml
datadog:
  codeLocations:
    - repositoryURL: https://example.com/repos/commerce-platform.git
      paths:
        - services/checkout/**
        - libraries/checkout-contract/**
```

Đây là placeholder và fragment cần đặt đúng trong một definition phù hợp, chưa được import. Đối chiếu [codeLocations trong Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/) và [schema code locations v3](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/datadog_code_locations.schema.json).

Chọn paths theo code thực của component. Glob quá rộng có thể gán thay đổi của service khác vào checkout; glob quá hẹp có thể bỏ thư viện chung có liên quan. Mapping phục vụ tính năng nào còn phụ thuộc khả năng và thiết lập của tính năng đó.

Không coi `CODEOWNERS`, repo owner và Catalog owner là cùng một nguồn tự động đồng bộ trong mọi tổ chức. File code ownership có thể nói ai review một đường dẫn, trong khi đội vận hành service có trách nhiệm khác. Nếu dùng integration để suy ownership, xác minh mapping và chủ sở hữu cuối cùng.

Một repo link cũng không tự cấp Datadog quyền scan toàn repository. Integration source code và quyền người dùng cần được quản lý riêng theo phạm vi cần thiết.

## 12. Chọn nguồn quản lý để tránh metadata bị ghi đè

Catalog definitions có thể được quản lý qua UI, source code integration hoặc automation. Khi lưu trong repository, Datadog hỗ trợ các tên như `service.datadog.yaml` và `entity.datadog.yaml` theo luồng import được cấu hình. Xem [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Tài liệu cũng cảnh báo cập nhật cùng service bằng cả source code integration và API có thể gây ghi đè ngoài ý muốn. Vì vậy, nhóm cần biết nơi nào quản lý field và đường cập nhật được công nhận.

Ví dụ mô hình lab:

| Thông tin | Nguồn chịu trách nhiệm giả định |
|---|---|
| Team membership | Nguồn danh tính/Teams theo quy trình tổ chức |
| Owner service và các link | Definition được nhóm quản lý |
| Tài liệu | Nơi lưu tài liệu có owner nội dung |
| Lịch trực | Công cụ trực vận hành đã chọn |
| Routing alert | Monitor/rules và cấu hình paging riêng |

Đây là ví dụ phân công, không yêu cầu mọi trường đều phải nằm trong Git. Điểm quan trọng là không để nhiều bên cùng sửa một thuộc tính mà không biết nguồn nào sẽ áp lại sau đó.

Nếu cần sửa khẩn qua UI trong môi trường có đồng bộ, ghi cách đưa thay đổi hợp lệ về nguồn quản lý. Việc màn hình hiện đúng ngay lúc lưu chưa chứng minh lần sync kế tiếp sẽ giữ nguyên.

Khi Team được quản lý qua hệ thống danh tính, việc sửa membership có thể phải thực hiện ở nguồn đó thay vì UI Datadog. Đối chiếu trạng thái quản lý của đội trong [Team Management](https://docs.datadoghq.com/account_management/teams/manage/).

## 13. Luồng bổ sung metadata trong môi trường được phép

Có thể dùng luồng sau khi đã xác định nguồn quản lý và phạm vi bài thực hành:

1. Tìm đúng entity bằng kind/name và context telemetry.
2. Đối chiếu owner Team thực, repo, tài liệu và nguồn trực với bên chịu trách nhiệm.
3. Chọn đúng đường chỉnh: UI hoặc definition/automation đang quản lý.
4. Điền các field theo schema đang dùng, giữ các metadata khác có ý nghĩa.
5. Xem validation/warnings và kiểm tra trước khi lưu/import.
6. Sau khi lưu, mở lại entity và đối chiếu kết quả hiển thị với dữ liệu mong muốn.
7. Ghi bằng chứng, owner duy trì và phần chưa xác minh.

Trong UI, Datadog có luồng tạo/chỉnh metadata, chuyển xem YAML/JSON và báo dữ liệu không hợp lệ; thao tác lưu cần Catalog Write phù hợp. Tham khảo [Create Entities — Through the Datadog UI](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/#through-the-datadog-ui).

Nếu chỉ thêm thông tin cho một service đã có, không tạo một entry gần giống để tránh phải tìm đúng tài nguyên. Trước hết kiểm tra danh tính và nguồn entry hiện tại.

Với nguồn repository, việc commit file và việc Catalog đã nhận bản mới là hai mốc. Xác minh kết quả đồng bộ, không chỉ nhìn diff của file. Không có quyền xem nguồn hoặc entity thì ghi giới hạn đó thay vì khẳng định import thành công.

Trường hợp có metadata kế thừa hoặc nhiều nguồn enrichment, cần hiểu giá trị đang hiển thị đến từ đâu. Đừng sửa một file rồi kết luận platform bỏ qua thay đổi nếu giá trị còn được một nguồn khác quản lý.

## 14. Kiểm tra bốn mức: schema, tham chiếu, nội dung và khả năng dùng

Một entry có thể pass ở mức đầu nhưng chưa hữu ích ở mức cuối:

| Mức kiểm tra | Ví dụ câu hỏi |
|---|---|
| Schema | Field đúng vị trí, type và phiên bản chưa? |
| Tham chiếu | Owner dẫn tới Team thật; repo/link trỏ đúng tài nguyên chưa? |
| Nội dung | Tài liệu còn mô tả đúng service và quy trình hiện tại không? |
| Khả năng dùng | Người xử lý có thể mở tài nguyên và tìm đường tiếp nhận đúng không? |

Schema validation không tự chứng minh một URL có nội dung đúng hay một owner đã nhận trách nhiệm. Chuỗi Team viết đúng kiểu string cũng chưa chứng minh khớp đối tượng mong muốn.

Với GitHub ingestion, Datadog hướng dẫn xem sự kiện lỗi bằng filter sau trong Event Management:

```text
source:software_catalog status:error
```

Đối chiếu [Create Entities — Integration validation](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/#integration-validation). Đây là query tham khảo, chưa chạy trong bài. Chọn timeframe và entry tương ứng; không thấy lỗi trong khoảng chưa phù hợp không tự là bằng chứng mọi thứ đã cập nhật.

Sau khi metadata được nhận, đọc lại từng nhóm:

- Owner: đúng Team và vai trò các đội bổ sung rõ ràng.
- Repository: đúng repo/component, biết nguồn đang duy trì và quan hệ với code mapping nếu cần.
- Tài liệu: link mở được bằng quyền phù hợp, nội dung có người duy trì.
- Thông tin trực: dẫn tới đúng lịch/đội/service paging, biết phần nào mới chỉ là tham chiếu.

Kiểm tra thông tin trực không tự yêu cầu bấm Page hoặc gửi email thử. Nếu bài thực hành bao gồm kiểm thử delivery, thực hiện theo đích và phạm vi được giao; ghi kết quả đó riêng với việc metadata đã được lưu.

## 15. Quản lý quyền và nội dung được chia sẻ

Các quyền liên quan không tự chuyển qua nhau:

| Quyền/khả năng | Không tự bảo đảm |
|---|---|
| Sửa Catalog entry | Có quyền đổi Team membership, repo hoặc lịch trực |
| Đọc Catalog | Mở được repo private hay tài liệu bị giới hạn |
| Là owner service | Có mọi quyền sửa tài nguyên trong các hệ thống liên quan |
| Là thành viên Team | Đang ở ca trực hoặc được gọi bằng mọi notification |
| Integration có credential hợp lệ | Người đọc có quyền xem mọi dữ liệu integration có thể cung cấp |

Nếu tổ chức dùng Team để quản lý access/routing, ownership có thể tham gia các policy đó. Cần kiểm tra chính sách hữu hiệu, không suy từ một tên owner hoặc một link.

Khi người trực không mở được tài liệu, tìm cách cấp phạm vi đọc phù hợp theo quy trình hiện có hoặc dùng tài liệu đã giảm thông tin đúng mục tiêu. Không đăng công khai tài nguyên nội bộ chỉ để giải quyết một link từ Catalog.

Trong metadata, dùng liên kết tới nơi quản lý secret thay vì chép secret. Tránh email cá nhân, số điện thoại hoặc chi tiết nhạy cảm không cần thiết nếu nguồn trực/đội đã cung cấp cách liên hệ được quản lý.

Description và contacts có thể được dùng ở nhiều màn hình hoặc workflow. Chọn nội dung mà người xem hợp lệ của Catalog được phép thấy; quyền của tài liệu nguồn không tự bảo vệ một phần nội dung đã được chép vào description.

Không tạo thêm Team hoặc đồng bộ mọi nhóm danh tính chỉ để một entry có owner. Bắt đầu từ đội vận hành thực, trách nhiệm được xác nhận và nguồn membership có chủ sở hữu.

## 16. Bàn giao khi service, repository hoặc đội thay đổi

Metadata thường sai dần sau các thay đổi bình thường: service đổi tên, repo tách/gộp, chuyển đội hoặc thay công cụ trực. Gắn bước cập nhật vào chính quy trình thay đổi đó giúp giảm link và owner lỗi thời.

Ví dụ service lab chuyển từ `checkout-operations-lab` sang `commerce-operations-lab`:

| Thành phần | Cần bàn giao |
|---|---|
| Primary owner | Đội mới xác nhận trách nhiệm và handle đúng |
| Additional owners | Giữ/bỏ các đội phối hợp theo vai trò hiện tại |
| Contacts | Kênh/email còn người tiếp nhận; bỏ liên hệ cũ ngoài ý muốn |
| Repository | Link và code path sau khi di chuyển/tách component |
| Tài liệu | Nội dung, người duy trì và quyền đọc |
| On-call | Nguồn lịch, service paging và routing liên quan |
| Nguồn definition | Cập nhật nguồn chuẩn để lần sync sau không quay về giá trị cũ |
| Tham chiếu khác | Monitor, SLO, dashboard hoặc công cụ dựa vào owner/service mapping |

Đổi Team owner không tự chuyển lịch sử, quyền hoặc Page đang mở giữa các đội/công cụ. Nếu có công việc đang xử lý, bàn giao người tiếp nhận và context theo quy trình incident riêng.

Repo rename có thể được nhà cung cấp redirect, nhưng không nên coi redirect là kế hoạch quản lý lâu dài cho mọi link và code mapping. Xác minh URL/path, nhánh và integration đã cập nhật đúng mục tiêu.

Service rename còn tác động tới identity telemetry. Chỉ sửa `metadata.name` mà nguồn vẫn phát service tag cũ có thể làm quan hệ không còn như mong muốn. Cần kế hoạch cho tên và tham chiếu thay vì đổi chữ ở một nơi.

Với hệ thống kế thừa metadata, kiểm tra giá trị sau bàn giao ở entity con liên quan. Một thay đổi cấp hệ thống/đội có thể ảnh hưởng nhiều entry hơn một service đang mở trên màn hình.

## 17. Tình huống minh họa: từ latency tới người có thể xử lý

Giả sử người trực lab thấy latency checkout tăng và mở service tương ứng trong Datadog. Đây là tình huống tự dựng, không phải incident đang xảy ra.

Một Catalog entry hữu ích hỗ trợ trình tự:

1. Xác nhận entity liên quan đúng service/environment đang điều tra.
2. Tìm owner `checkout-operations-lab` và biết đội phối hợp platform khi cần.
3. Mở runbook điều tra latency, xem bước kiểm tra metric/log/trace phù hợp.
4. Từ repo link hoặc code mapping, tìm component và thay đổi liên quan.
5. Mở nguồn trực hiện hành để xác định đường tiếp nhận theo quy trình lab.
6. Bàn giao context và bằng chứng cho đội phù hợp nếu vượt phạm vi của người đang điều tra.

Các lỗi Catalog có thể làm trình tự đứt ở những đoạn khác nhau:

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| Owner là đội đã giải thể | Ai tiếp nhận service sau tái tổ chức và nguồn metadata nào còn cũ? |
| Repo mở được nhưng sai component | Identity/mapping và vị trí code thực |
| Runbook nói về kiến trúc cũ | Owner tài liệu và thay đổi chưa được cập nhật |
| Link lịch trực chỉ là ảnh từ tháng trước | Nguồn lịch động và người chịu trách nhiệm duy trì |
| Có on-call box nhưng route cảnh báo vẫn sai | Tách mapping hiển thị với monitor/rule và cấu hình paging |
| Đã sửa UI nhưng hôm sau quay lại | Nguồn definition/sync đang ghi đè |
| Một người mở được doc, người trực khác không mở được | Quyền của từng danh tính và tài nguyên liên quan |

Một link hoặc owner sai là vấn đề cần sửa, nhưng không tự là nguyên nhân latency. Tiếp tục phân biệt dữ liệu điều tra hệ thống với dữ liệu giúp tìm người/tài liệu; cả hai đều cần để xử lý hiệu quả.

Nếu không tìm được owner chắc chắn, ghi khoảng hở và theo đường tiếp nhận chung đã có của tổ chức. Không gán ngẫu nhiên đội có tên giống service để làm entry trông hoàn chỉnh.

## 18. Bài thực hành với một service lab

Mục tiêu là hoàn thành một hồ sơ metadata có thể kiểm chứng. Có thể làm phần thiết kế bằng ví dụ v3 khi chưa có quyền cập nhật tài khoản; không cần gửi Page hay cài integration để chứng minh đã hiểu cấu trúc.

### Bước 1: xác định danh tính và nguồn quản lý

Ghi kind/name, telemetry identifier, organization/site và schema đang dùng. Xác nhận entry hiện có được quản lý từ UI, repository hay automation nào.

Nếu chưa biết, giữ phần đó là chưa xác minh. Không tạo entry khác để né nguồn cũ.

### Bước 2: lập ánh xạ bốn nhóm thông tin

```text
Primary owner Team:
Additional owners và vai trò nếu có:
Contact thông thường:
Repository/component:
Tài liệu kiến trúc:
Runbook điều tra:
Nguồn lịch/đội/service trực:
Đường paging được cấu hình ở đâu, nếu có:
```

Dùng Team và tài nguyên lab được phép. Với phần thiết kế giả định, giữ rõ placeholder; không báo các URL mẫu là link hoạt động.

### Bước 3: soạn definition theo đúng schema

Dùng mẫu v3 nếu môi trường hỗ trợ và đã chọn v3. Nếu đang dùng v2.2, theo schema v2.2 tương ứng hoặc lập kế hoạch migration riêng; không ghép field hai phiên bản.

Chỉ thêm codeLocations hoặc integration block khi có mục tiêu và mapping cụ thể. Đừng thêm các phần không được dùng chỉ để YAML giống một ví dụ đầy đủ trên internet.

### Bước 4: xác minh theo phạm vi bài tập

Nếu được phép import/update, thực hiện ở đúng nguồn quản lý rồi readback Catalog. Đối chiếu owner, contacts, links và các cảnh báo schema. Nếu chỉ được đọc, kiểm tra cấu hình có sẵn và lập thay đổi đề xuất; ghi rõ chưa áp dụng.

Thử mở tài nguyên bằng danh tính cần sử dụng với quyền phù hợp. Đọc lịch và mapping; để kiểm thử Page/delivery thành một bước riêng chỉ khi nằm trong bài được giao.

### Bước 5: bàn giao kết quả đúng mức

Tách các kết luận:

- Definition đã được soạn hay đã được Catalog nhận.
- Team đã được liên kết thật hay mới là handle giả định.
- URL đúng cú pháp, mở được, và nội dung đã được xác nhận tới mức nào.
- Thông tin trực là link, integration context hay routing đã kiểm chứng.
- Nguồn quản lý và owner duy trì đã rõ hay còn thiếu.

Đầu ra của bài tập là một entry/hồ sơ giúp người khác tìm được đúng đội, code, hướng dẫn và nguồn trực. Việc YAML không báo lỗi chưa đủ để tuyên bố toàn bộ quy trình vận hành đã sẵn sàng.

## 19. Mẫu hồ sơ duy trì Catalog entry

Có thể dùng mẫu sau để bàn giao:

```text
Entity kind/name / telemetry identifier / site:
Schema và nguồn definition đang quản lý:
Primary owner Team và bằng chứng xác nhận:
Additional owners, vai trò và phạm vi phối hợp:
Contact thông thường và người duy trì kênh:
Repository/component và mục đích từng link:
Code mapping/glob nếu có; tính năng đang sử dụng:
Tài liệu kiến trúc/runbook và owner nội dung:
Nguồn lịch trực, đội/service paging và múi giờ liên quan:
Mapping thông tin trực và routing được cấu hình ở đâu:
Quyền đọc/sửa cần thiết cho người sử dụng:
Mốc kiểm tra schema, readback và link/content:
Phần delivery/tiếp nhận đã hoặc chưa kiểm chứng:
Thay đổi gần đây và tham chiếu có thể chịu tác động:
Điều kiện cần rà lại khi service, đội, repo hoặc lịch đổi:
Người chịu trách nhiệm và khoảng hở còn lại:
```

Giữ thông tin tham chiếu đủ dùng, không đưa token hoặc dữ liệu nhạy cảm vào hồ sơ. Khi một chi tiết chưa xác minh, nêu đúng giới hạn và người cần phối hợp.

Owner, repository, tài liệu và thông tin trực tạo thành đường nối giữa tín hiệu quan sát và khả năng hành động. Gắn chúng vào đúng entity, kiểm tra quan hệ thực và duy trì cùng vòng đời thay đổi giúp Datadog Catalog trở thành điểm vào hữu ích khi điều tra và vận hành service.
