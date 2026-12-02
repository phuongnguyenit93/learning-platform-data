# Diễn tập lỗi tích hợp, nâng cấp và phục hồi portal với bằng chứng

> **Chương:** Thực hành  
> **Mô-đun:** DEVOPS_BACKSTAGE  
> **Phạm vi:** diễn tập vận hành một Backstage developer portal có Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin và tích hợp DevOps; kiểm tra lỗi tích hợp, nâng cấp có kiểm soát, phục hồi và lưu bằng chứng để quyết định release.

## 1. Mục tiêu thực hành

Bài lab mô phỏng một đợt vận hành portal nội bộ. Người học sẽ thực hiện trên môi trường development hoặc staging được cô lập, có thể quan sát backend log, database, nguồn Git, identity provider và hệ thống lưu trữ TechDocs.

Sau bài này, người học có thể:

1. Lập bản đồ thành phần Backstage và các dependency cần kiểm tra khi portal gặp sự cố.
2. Xác định lỗi thuộc Catalog, xác thực/danh tính, Software Templates, TechDocs, plugin hay kết nối tới công cụ DevOps.
3. Thu thập bằng chứng từ giao diện, backend log, Catalog entity, Scaffolder task, build log và trạng thái Kubernetes.
4. Diễn tập một số lỗi tích hợp có kiểm soát, khôi phục cấu hình và xác minh chức năng liên quan.
5. Lập kế hoạch nâng cấp Backstage cùng plugin/dependency, kiểm tra cấu hình và database migration trước khi triển khai.
6. Rollout phiên bản mới, xác nhận các luồng quan trọng và thực hiện rollback hoặc roll-forward theo tình trạng dữ liệu.
7. Viết release record có thời điểm, phiên bản, người thực hiện, kết quả kiểm thử, quyết định và rủi ro còn lại.

**Nguyên tắc của bài lab:** mỗi lần chỉ tạo một lỗi có chủ đích, lưu trạng thái trước khi sửa, ghi rõ thay đổi đã thực hiện và xác minh kết quả sau phục hồi. Không đưa lỗi thử nghiệm hoặc token thử nghiệm vào portal production.

## 2. Kịch bản và sơ đồ hệ thống

Một nhóm nền tảng vận hành portal tên Developer Hub. Portal cung cấp:

- **Software Catalog:** danh mục Component, API, System, Resource và Group; mỗi entity có owner và metadata để người dùng tìm dịch vụ, nhóm chịu trách nhiệm và tài liệu liên quan.
- **Software Templates / Scaffolder:** tạo skeleton repository, áp dụng cấu hình chuẩn và đăng ký entity mới vào Catalog.
- **TechDocs:** dựng tài liệu từ repository và hiển thị trong portal.
- **Plugins:** giao diện và backend plugin phục vụ quan sát pipeline, triển khai hoặc thông tin vận hành.
- **Identity and access:** đăng nhập qua nhà cung cấp danh tính của tổ chức, ánh xạ người dùng/nhóm và kiểm soát quyền.
- **Integrations:** kết nối SCM, CI/CD, Kubernetes, hệ thống ticket hoặc dịch vụ nội bộ.

Luồng phụ thuộc ở mức logic:

~~~text
Developer
   |
   v
Backstage frontend
   |
   v
Backstage backend
   |------ Auth / Identity provider
   |------ Software Catalog ------ SCM repositories / catalog-info.yaml
   |------ Scaffolder ------------ SCM API / repository permissions
   |------ TechDocs -------------- docs source / generator / publisher storage
   |------ Custom plugins -------- CI/CD / Kubernetes / internal APIs
   |
   +------ PostgreSQL (nếu dùng cấu hình production)
   +------ Secret/configuration provider
~~~

Sơ đồ không hàm ý mọi cài đặt Backstage dùng cùng một topology. Một số plugin chạy tác vụ trong backend, một số dùng dịch vụ ngoài; TechDocs có thể build trong CI hoặc trong backend tùy kiến trúc; database và publisher phụ thuộc cấu hình triển khai thực tế.

### 2.1. Giả định lab

- Có source repository của Backstage portal và quyền đọc cấu hình triển khai.
- Có namespace Kubernetes staging hoặc môi trường tương đương.
- Có một SCM sandbox, một identity test tenant hoặc tài khoản thử nghiệm, database staging và nơi lưu TechDocs.
- Có ít nhất một entity Catalog, một template, một bộ tài liệu TechDocs và một plugin tích hợp để kiểm tra.
- Có quyền xem log và trạng thái deployment; thay đổi secret do người có quyền thực hiện.
- Không sử dụng dữ liệu người dùng thật, token production hoặc repository chứa mã nguồn nhạy cảm trong bài lab.

Nếu portal chạy trên VM hoặc nền tảng managed service, thay lệnh Kubernetes bằng lệnh quan sát tương ứng; các bước kiểm tra chức năng vẫn giữ nguyên.

## 3. Chuẩn bị và ghi nhận baseline

Trước khi gây lỗi, ghi lại release đang chạy để có điểm so sánh.

### 3.1. Lập inventory phiên bản

Thu thập:

| Thành phần | Thông tin cần ghi |
|---|---|
| Backstage app/backend | Git commit, image digest, phiên bản package và thời điểm build |
| Plugins | Tên package, phiên bản, frontend/backend, cấu hình liên quan |
| Node runtime/package manager | Phiên bản được repository yêu cầu |
| Configuration | Commit cấu hình và danh sách secret reference; không ghi secret value |
| Database | Engine, schema/migration state và bản backup gần nhất |
| Catalog | Số entity, entity lỗi và nguồn location/provider |
| Scaffolder | Template được bật, action được cài và quyền SCM |
| TechDocs | Builder, publisher, storage và kết quả build gần nhất |
| Integrations | SCM/CI/CD/Kubernetes/identity endpoint và trạng thái kiểm tra |
| Runtime | Namespace, Deployment, replica, resource request/limit, Service và Ingress |

Lưu inventory trong release record của lab. Nếu không xác định được image digest, commit hoặc cấu hình đang chạy thì chưa có baseline đủ tin cậy để bắt đầu nâng cấp.

### 3.2. Kiểm tra sức khỏe hiện tại

Với Kubernetes, thay namespace, label và tên Deployment theo môi trường thực:

~~~bash
kubectl config current-context
kubectl -n backstage-staging get deploy,rs,pods,svc,ingress
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging get events --sort-by=.lastTimestamp
kubectl -n backstage-staging get pods -l app=backstage -o wide
~~~

Chọn một Pod và đọc log theo container thực tế:

~~~bash
kubectl -n backstage-staging logs pod/BACKSTAGE_POD -c backstage --since=15m
~~~

Đường dẫn health endpoint phụ thuộc plugin và cấu hình backend. Nếu môi trường đã bật endpoint kiểm tra sức khỏe, gọi đúng URL được cấu hình và ghi lại status/latency. Không coi một HTTP 200 đơn lẻ là bằng chứng mọi plugin đều hoạt động.

### 3.3. Smoke test baseline

Thực hiện bằng một tài khoản thử nghiệm có quyền phù hợp:

- Đăng nhập và đăng xuất.
- Tìm một Component trong Catalog; mở entity và xác nhận owner, lifecycle, repository và TechDocs link.
- Mở trang Catalog entity để kiểm tra các plugin card có dữ liệu.
- Chạy template trong sandbox để tạo repository thử nghiệm hoặc chạy tới bước an toàn đã cấu hình.
- Mở TechDocs và xác nhận một trang có nội dung mới nhất.
- Mở plugin DevOps và truy vấn một pipeline/deployment thử nghiệm.
- Kiểm tra quyền: người dùng thường chỉ thấy hoặc thực hiện những hành động được cấp.

Ghi kết quả PASS/FAIL, URL hoặc entity ref, task ID, commit/release ID và thời điểm. Không lưu cookie, access token hay secret vào ảnh chụp hoặc log đính kèm.

## 4. Chuẩn bị khả năng phục hồi trước khi nâng cấp

Backstage là ứng dụng có cấu hình, package, plugin, database và dữ liệu tích hợp. Khôi phục image mà không khôi phục đúng cấu hình hoặc không tương thích database có thể khiến portal tiếp tục lỗi.

### 4.1. Tạo điểm khôi phục

Trước khi nâng cấp:

1. Ghi Git commit đang chạy và image digest của portal.
2. Lưu bản cấu hình đã loại secret value; lưu lại tên secret và version/reference của secret manager.
3. Tạo backup database nhất quán theo cơ chế của database đang dùng.
4. Kiểm tra backup hoàn tất, thời điểm backup và phạm vi database/schema.
5. Xác định cách restore vào một database staging tách biệt; nếu có thể, thực hiện thử restore.
6. Xác nhận các file TechDocs có thể build lại từ source hoặc publisher storage có cơ chế backup phù hợp.
7. Giữ nguyên catalog source, template source và plugin config trong Git.
8. Ghi RTO/RPO của bài lab hoặc mục tiêu phục hồi đã được đội vận hành thống nhất.

Không in hoặc commit token. Secret nên được inject qua Secret/Kubernetes Secret/external secret manager phù hợp, với quyền đọc tối thiểu.

### 4.2. Phân biệt các loại dữ liệu cần bảo vệ

| Dữ liệu | Nguồn khôi phục | Kiểm tra sau phục hồi |
|---|---|---|
| Catalog entity | catalog-info.yaml, entity provider/location và database catalog | Entity được ingest, owner và relation đúng |
| Template | Repository chứa template và cấu hình action | Template hiển thị, task chạy đúng quyền |
| TechDocs | Markdown/MkDocs source và publisher storage | Build/publish thành công, portal đọc được trang |
| Plugin config | Git/configuration source và secret reference | Plugin khởi động và gọi đúng endpoint |
| Identity mapping | Cấu hình auth resolver, user/group entity và IdP | Đăng nhập, định danh và quyền đúng |
| Scaffolder task state | Database và trạng thái task theo cấu hình triển khai | Task history cần thiết còn truy cập được |
| Database | Backup/restore database | Schema, migration và các plugin đọc/ghi bình thường |

Không giả định tất cả nội dung Catalog hoặc TechDocs chỉ nằm trong database. Nguồn chuẩn của entity, tài liệu và cấu hình cần được xác định theo kiến trúc thực tế.

## 5. Diễn tập lỗi tích hợp Catalog và metadata ownership

### 5.1. Tạo lỗi có kiểm soát

Trong sandbox, chọn một cách gây lỗi:

- Một catalog location trỏ tới đường dẫn repository sai hoặc file catalog descriptor không tồn tại.
- Repository không cho phép token tích hợp đọc nội dung.
- Entity thiếu trường owner hoặc owner trỏ tới Group chưa được ingest.
- Entity provider không đồng bộ do quyền truy cập hoặc cấu hình endpoint.

Không xóa hàng loạt entity và không sửa repository production để tạo lỗi.

### 5.2. Chẩn đoán

1. Tìm entity hoặc location bị lỗi trong Catalog UI.
2. Ghi entity ref, origin/location và thông báo lỗi.
3. Đối chiếu catalog descriptor trong repository, thường là catalog-info.yaml.
4. Kiểm tra quyền đọc repository của integration identity.
5. Xem log backend quanh thời điểm refresh/ingestion.
6. Phân biệt lỗi fetch nguồn, parse descriptor, validation schema và unresolved relation.

Ví dụ descriptor Component tối thiểu:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API xử lý đơn hàng
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

Ví dụ dùng annotation GitHub minh họa; nếu tổ chức dùng GitLab hoặc SCM khác, annotation và integration phải khớp plugin tương ứng. Entity reference owner phải trỏ tới Group hợp lệ đã có trong Catalog.

### 5.3. Khôi phục và xác minh

- Sửa location/descriptor hoặc cấp quyền đọc tối thiểu cho integration identity.
- Refresh location/entity bằng thao tác quản trị được hỗ trợ trong portal.
- Chờ ingestion hoàn tất và đọc lại trạng thái entity.
- Xác nhận owner resolve thành Group thật, relation hiển thị đúng và repository link mở được.
- Chạy lại smoke test Catalog với tài khoản người dùng thường.

**Bằng chứng cần lưu:** entity ref, location, lỗi trước sửa, commit sửa descriptor/config, thời điểm refresh và trạng thái sau phục hồi. Che token và thông tin xác thực khỏi bằng chứng.

## 6. Diễn tập lỗi đăng nhập và ánh xạ danh tính

### 6.1. Kịch bản

Dùng tenant/tài khoản thử nghiệm để mô phỏng một lỗi như callback URL không khớp, provider config sai, user resolver không ánh xạ được tài khoản hoặc Group membership chưa được đồng bộ.

Không tắt xác thực để “sửa nhanh” portal và không cấp quyền admin cho toàn bộ người dùng để vượt qua lỗi.

### 6.2. Quy trình điều tra

1. Ghi lại provider, môi trường, thời điểm, user test và bước đăng nhập gặp lỗi.
2. Kiểm tra redirect/callback URL cấu hình ở cả Backstage và identity provider.
3. Kiểm tra client ID/issuer/audience theo tài liệu provider; chỉ xác minh sự hiện diện và version của secret, không in giá trị.
4. Đọc log auth backend và lỗi callback đã được làm sạch thông tin nhạy cảm.
5. Kiểm tra sign-in resolver và quy tắc ánh xạ identity sang user entity.
6. Kiểm tra user/group entity có tồn tại trong Catalog và membership có đúng không.
7. Xác nhận permission policy không vô tình từ chối hoặc cấp quyền quá rộng.

### 6.3. Xác minh sau sửa

- Tài khoản test đăng nhập được.
- Identity được ánh xạ tới đúng user entity.
- Group/owner relation cần thiết được resolve.
- Tài khoản thường và tài khoản quản trị có quyền đúng vai trò.
- Đăng xuất và đăng nhập lại không để session lỗi.
- Các hành động nhạy cảm vẫn bị từ chối khi tài khoản không đủ quyền.

Ghi provider, user test giả lập, resolver rule revision và kết quả. Không lưu ID nhạy cảm, cookie, token hoặc nội dung claim có thể nhận dạng người dùng.

## 7. Diễn tập lỗi Software Templates / Scaffolder

### 7.1. Kịch bản lỗi

Một template tạo service repository nhưng task thất bại ở bước publish hoặc register Catalog. Các nguyên nhân có thể gồm:

- Template skeleton thiếu file hoặc sai cấu trúc.
- Action cần thiết chưa được cài/đăng ký ở backend package phù hợp.
- Integration credentials thiếu quyền tạo repository.
- Tham số bắt buộc không được truyền hoặc không được validate.
- Repository được tạo nhưng bước đăng ký Catalog thất bại.
- Permission policy chặn người dùng chạy template hoặc gọi action.

### 7.2. Chẩn đoán theo task

1. Mở Scaffolder task và ghi task ID.
2. Xác định step cuối cùng thành công và step đầu tiên thất bại.
3. Đọc log của step; xác định lỗi input, action, SCM API hay Catalog registration.
4. Kiểm tra template YAML và schema parameters.
5. Kiểm tra action đã được đăng ký trong backend package phù hợp.
6. Kiểm tra SCM integration và quyền của service identity.
7. Kiểm tra repository có được tạo một phần hay chưa trước khi chạy lại.

Không chạy lặp task publish khi chưa kiểm tra trạng thái repository, vì có thể tạo repository trùng hoặc tạo side effect ngoài ý muốn.

### 7.3. Khôi phục

Sửa template/action/config trong branch lab; kiểm tra bằng tài khoản thử nghiệm. Chạy lại template với tên repository mới duy nhất trong sandbox. Xác nhận:

- Task kết thúc thành công và các step có log.
- Repository được tạo với skeleton, README và catalog descriptor mong muốn.
- Entity được đăng ký và resolve owner.
- Các file TechDocs cần thiết có mặt.
- Người dùng không có quyền không thể chạy hành động vượt policy.

Ví dụ phần metadata của template:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: basic-service
  title: Tạo service cơ bản
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
      properties:
        name:
          title: Tên service
          type: string
  steps:
    - id: fetch
      name: Tạo skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: PARAMETER_NAME_FROM_INPUT
~~~

Đây là trích đoạn minh họa cấu trúc template, chưa phải template hoàn chỉnh để publish repository. Các action publish và catalog register phải được bổ sung theo SCM, plugin và policy của môi trường.

## 8. Diễn tập lỗi TechDocs và plugin DevOps

### 8.1. TechDocs

**Kịch bản:** trang TechDocs không cập nhật hoặc trả lỗi sau khi repository thay đổi.

Kiểm tra theo thứ tự:

1. Repository có thư mục docs và file cấu hình MkDocs theo chuẩn của dự án không?
2. Navigation có trỏ tới file tồn tại không?
3. Dependency/theme/plugin của MkDocs có cài được trong build environment không?
4. Generator có build được tài liệu từ source không?
5. Publisher có quyền ghi vào storage đích không?
6. Backstage backend có quyền đọc đúng publisher storage không?
7. Entity Catalog có annotation/metadata TechDocs phù hợp với cách triển khai của tổ chức không?

Chạy lệnh generator trong đúng repository và cùng môi trường CI đã cấu hình:

~~~bash
npx @techdocs/cli generate --no-docker
~~~

Lệnh trên chỉ minh họa trường hợp CLI và dependency đã được cài, môi trường build hỗ trợ chế độ không dùng Docker. Dùng chính lệnh build/publish của pipeline đang vận hành để kiểm chứng end-to-end; tham số publisher và storage phụ thuộc cấu hình thực tế.

Sau khi sửa, xác nhận build thành công, artifact được publish, trang trong portal hiển thị nội dung mới và liên kết nội bộ không bị hỏng. Không kết luận TechDocs đã phục hồi chỉ vì file Markdown tồn tại trong repository.

### 8.2. Plugin tích hợp DevOps

**Kịch bản:** plugin hiển thị trang nhưng không tải được dữ liệu pipeline/deployment.

Phân loại triệu chứng:

| Triệu chứng | Vùng cần kiểm tra |
|---|---|
| Route frontend không tồn tại | Plugin page/route chưa được đăng ký hoặc đường dẫn sai |
| UI tải nhưng API 404 | Backend plugin/router chưa mount hoặc API path không khớp |
| API 401/403 | Identity, permission policy hoặc credential của integration |
| API 5xx/timeout | Backend plugin, proxy, DNS, network hoặc dịch vụ ngoài |
| Dữ liệu cũ | Cache, polling, webhook hoặc đồng bộ dữ liệu |
| Chỉ một entity lỗi | Annotation/entity metadata hoặc quyền truy cập repository/project |

Kiểm tra cấu hình integration và secret reference, endpoint, TLS trust, network policy và quyền API. Dùng request kiểm tra read-only nếu hệ thống hỗ trợ. Không thay token production trong lúc diễn tập.

Sau sửa, xác nhận plugin trả dữ liệu đúng project/repository, thời gian cập nhật hợp lý và người dùng chỉ xem được tài nguyên họ được phép truy cập.

## 9. Thực hành nâng cấp Backstage có kiểm soát

Nâng cấp portal có thể thay đổi package, backend plugin, cấu hình, database migration và giao diện. Không cập nhật riêng một package bất kỳ nếu chưa kiểm tra ma trận tương thích của release đang dùng.

### 9.1. Lập kế hoạch nâng cấp

1. Chọn release mục tiêu từ thông tin phát hành và migration guide chính thức của Backstage cùng plugin liên quan.
2. Ghi phiên bản hiện tại và mục tiêu của core packages, app/backend, plugin và thư viện tích hợp.
3. Đọc breaking changes, deprecated APIs, yêu cầu runtime và migration notes.
4. Kiểm tra custom plugin có phụ thuộc API đã thay đổi không.
5. Kiểm tra cấu hình auth, catalog provider, scaffolder actions, TechDocs publisher và integration.
6. Xác định database migration và thứ tự triển khai.
7. Chọn chiến lược rollout phù hợp với topology portal; xác định cách giữ tương thích giữa các backend instance nếu chạy nhiều replica.

Không suy đoán phiên bản mục tiêu từ ví dụ trong bài. Dùng release line đã được đội dự án phê duyệt và khóa package theo lockfile của repository.

### 9.2. Kiểm tra trong branch nâng cấp

Trong repository Backstage, chạy các bước tương ứng với package manager và scripts thực tế của dự án. Ví dụ:

~~~bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:all
~~~

Các script có thể khác theo cấu trúc repository; nếu một script không tồn tại, dùng lệnh được khai báo trong package.json và pipeline của dự án. Không bỏ qua lỗi typecheck/test chỉ để tạo image.

Tiếp theo:

- Kiểm tra cấu hình với công cụ validation của phiên bản Backstage đang dùng.
- Build frontend/backend và container image từ cùng commit.
- Scan dependency/image theo policy của tổ chức.
- Kiểm tra plugin frontend và backend được đăng ký đúng.
- Kiểm tra Catalog, Scaffolder, TechDocs và auth trên môi trường staging.
- Kiểm tra database migration theo hướng dẫn plugin/release; xác định migration có tương thích với binary cũ hay không.

### 9.3. Triển khai staging

- Dùng database staging được restore từ snapshot phù hợp hoặc dữ liệu giả lập.
- Deploy image mới bằng digest bất biến.
- Quan sát Pod/Deployment và backend log.
- Chạy lại toàn bộ smoke test tại mục 3.
- Kiểm tra các luồng tích hợp ở mục 5–8.
- Chạy thử một Scaffolder task an toàn và TechDocs build/publish.
- So sánh số entity lỗi, thời gian tải portal, error rate và plugin task failure với baseline.

Chỉ chuyển sang production khi tất cả gate bắt buộc đạt và người phụ trách đã xem evidence.

### 9.4. Rollout production và kiểm tra sau triển khai

Với Kubernetes, ví dụ quan sát Deployment:

~~~bash
kubectl -n backstage-prod rollout status deployment/backstage --timeout=10m
kubectl -n backstage-prod get deploy,rs,pods -l app=backstage
kubectl -n backstage-prod get events --sort-by=.lastTimestamp
~~~

Sau rollout, chạy smoke test từ đường truy cập người dùng. Kiểm tra:

- Đăng nhập, identity resolver và quyền.
- Catalog ingestion, entity owner và relation.
- Scaffolder task ở sandbox.
- TechDocs generation/publishing và hiển thị.
- Plugin frontend/backend và tích hợp DevOps.
- Backend log, latency, error rate, restart và database connection.
- Tác vụ định kỳ, cache và các background task có chạy đúng số lần mong muốn.

Nếu có nhiều backend replica, kiểm tra scheduled task, lock, cache và tác vụ nền theo cách triển khai cụ thể để tránh chạy trùng hoặc tranh chấp. Không giả định scale replica luôn an toàn cho mọi plugin.

## 10. Diễn tập quyết định rollback hay roll-forward

### 10.1. Khi rollback ứng dụng có thể phù hợp

Rollback image/config về release đã biết tốt khi:

- Lỗi thuộc binary hoặc cấu hình mới.
- Database migration vẫn tương thích với binary cũ.
- Secret và endpoint cũ còn hiệu lực.
- Plugin/task đang chạy có thể tiếp tục hoặc được xử lý an toàn.
- Có image digest và cấu hình của bản cũ.
- Việc quay lại không làm mất dữ liệu đã ghi kể từ lúc release.

Sau thao tác rollback, chạy lại smoke test và xác minh backend log, Catalog, auth, Scaffolder, TechDocs và plugin.

### 10.2. Khi cần roll-forward hoặc phục hồi dữ liệu riêng

Nếu migration đã xóa/đổi cấu trúc khiến phiên bản cũ không thể chạy, hoặc dữ liệu mới đã được ghi theo format không tương thích, rollback image có thể làm tình hình xấu hơn. Khi đó:

1. Dừng rollout hoặc giảm phạm vi sử dụng chức năng lỗi.
2. Giữ nguyên bằng chứng và xác định thời điểm bắt đầu lỗi.
3. Đánh giá database migration, task đang chạy và dữ liệu bị tác động.
4. Chọn forward fix tương thích hoặc quy trình restore/compensation đã được phê duyệt.
5. Đối soát dữ liệu sau khôi phục và kiểm tra các plugin phụ thuộc.

Restore database từ backup có thể làm mất các thay đổi hợp lệ phát sinh sau thời điểm backup. Chỉ thực hiện trong lab theo kịch bản đã chuẩn bị; production cần quy trình phục hồi dữ liệu và quyết định của người chịu trách nhiệm.

### 10.3. Bảng quyết định

| Dấu hiệu | Hành động ban đầu | Điều kiện xác nhận |
|---|---|---|
| Image mới crash, schema chưa đổi | Rollback image/config | Bản cũ Ready, portal smoke test đạt |
| Plugin lỗi do config endpoint | Khôi phục config revision hoặc sửa endpoint | API plugin hoạt động và quyền vẫn đúng |
| Auth resolver sai | Sửa resolver/identity mapping | User/group đúng, permission test đạt |
| Catalog source bị lỗi | Khôi phục location/credential hoặc descriptor | Entity ingest và owner relation đúng |
| Scaffolder publish lỗi một phần | Kiểm tra repository/task state trước khi chạy lại | Không tạo side effect trùng, task mới thành công |
| TechDocs publisher lỗi | Khôi phục quyền/storage và publish lại | Artifact đọc được từ portal |
| Database migration không tương thích | Dừng rollout, đánh giá roll-forward/restore | Schema và dữ liệu được xác minh; không chỉ dựa vào rollout status |

## 11. Bộ bằng chứng và tiêu chí hoàn thành

Mỗi sự cố trong lab phải có record tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Incident/Lab ID | Mã lần diễn tập |
| Portal release | Commit, image digest, package versions |
| Environment | Cluster/namespace hoặc môi trường staging |
| Thời điểm | Bắt đầu lỗi, phát hiện, bắt đầu sửa, phục hồi |
| Thành phần | Catalog/Auth/Scaffolder/TechDocs/plugin/database/runtime |
| Triệu chứng | Lỗi quan sát được và phạm vi người dùng/luồng bị ảnh hưởng |
| Bằng chứng trước sửa | Log đã làm sạch, entity ref, task ID, build ID, event |
| Nguyên nhân | Cấu hình, quyền, code, dependency, migration hoặc dữ liệu |
| Thay đổi | Commit/config revision/secret version reference đã thay |
| Kiểm tra sau sửa | Smoke test, API result, entity state, task result, docs page |
| Quyết định | PASS / FAIL / HOLD / ROLLBACK / ROLL-FORWARD |
| Người thực hiện | Tài khoản/role vận hành theo audit policy |
| Rủi ro còn lại | Dependency chưa thử, giới hạn dữ liệu hoặc bước thủ công |

Không đưa token, password, private key, cookie, access token hay dữ liệu cá nhân vào record. Khi cần chứng minh credential được dùng đúng, chỉ ghi secret reference/version và kết quả kiểm tra quyền.

### 11.1. Gate PASS

Bài lab chỉ PASS khi:

- Baseline và release identity được ghi đầy đủ.
- Các lỗi thử nghiệm được tạo trong môi trường cô lập và có thể tái hiện.
- Nguyên nhân gốc được xác định bằng log/trạng thái phù hợp.
- Catalog owner, identity, Scaffolder, TechDocs và plugin được kiểm tra theo phạm vi lab.
- Nâng cấp được build/test/staging và có migration plan.
- Rollback hoặc roll-forward được thực hiện trong môi trường lab.
- Smoke test sau phục hồi đạt và không còn lỗi nghiêm trọng.
- Evidence đủ để người khác đọc lại và tái hiện quyết định.

Nếu thiếu log, không xác định được release đang chạy hoặc không kiểm chứng được database state, đánh dấu HOLD/INCONCLUSIVE thay vì PASS.

### 11.2. Checklist cuối bài

- [ ] Có sơ đồ dependency và inventory release.
- [ ] Đã ghi baseline portal và smoke test.
- [ ] Có backup/restore plan và đã xác minh điểm khôi phục.
- [ ] Đã diễn tập lỗi Catalog/ownership.
- [ ] Đã diễn tập lỗi auth/identity và kiểm tra permission.
- [ ] Đã diễn tập Scaffolder task failure, kiểm tra side effect trước retry.
- [ ] Đã diễn tập TechDocs build/publish failure.
- [ ] Đã kiểm tra frontend/backend plugin và integration.
- [ ] Đã kiểm tra release notes, package compatibility và database migration.
- [ ] Đã build/test/staging trước production rollout.
- [ ] Đã kiểm tra chức năng sau nâng cấp.
- [ ] Đã diễn tập rollback hoặc roll-forward và xác minh dữ liệu.
- [ ] Đã lưu evidence, quyết định, người thực hiện và rủi ro còn lại.

## 12. Câu hỏi tự đánh giá

1. Vì sao Catalog entity có thể hiển thị nhưng owner relation vẫn không resolve?  
   *Vì entity owner có thể trỏ tới Group chưa được ingest, sai namespace/kind/name hoặc metadata không hợp lệ.*

2. Khi Scaffolder task thất bại ở bước publish, vì sao không nên bấm chạy lại ngay?  
   *Repository có thể đã được tạo một phần; cần kiểm tra side effect và trạng thái trước để tránh tạo trùng.*

3. Vì sao TechDocs build thành công chưa chứng minh tài liệu đã hiển thị trong portal?  
   *Còn bước publish, quyền storage, cấu hình publisher và backend đọc artifact.*

4. Vì sao không nên khôi phục portal bằng cách tắt auth hoặc cấp quyền admin rộng?  
   *Cách đó che lỗi identity và tạo rủi ro truy cập vượt quyền; phải sửa resolver/provider và xác minh permission.*

5. Khi nào rollback image có thể không an toàn?  
   *Khi database migration hoặc dữ liệu đã thay đổi theo cách binary cũ không còn tương thích.*

6. Bằng chứng nào cho thấy portal thực sự phục hồi?  
   *Smoke test theo từng luồng, trạng thái entity/task/docs, API plugin, log, metrics và kiểm tra quyền đều đạt sau thao tác phục hồi.*

**Kết quả cuối cùng của bài thực hành** là một release/incident record có thể kiểm tra lại: người vận hành biết portal đang chạy phiên bản nào, lỗi xuất hiện ở thành phần nào, thay đổi nào khắc phục lỗi, chức năng nào đã được xác minh và vì sao quyết định nâng cấp, rollback hoặc roll-forward là an toàn trong môi trường đã thử nghiệm.
