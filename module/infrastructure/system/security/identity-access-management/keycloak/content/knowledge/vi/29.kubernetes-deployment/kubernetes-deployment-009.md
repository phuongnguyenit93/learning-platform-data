# Import realm trong quy trình tự động

Import realm có thể giúp tạo môi trường Keycloak theo một đầu vào đã được kiểm soát. Tuy nhiên, một file JSON được mount vào pod không tự trở thành cơ chế đồng bộ cấu hình liên tục. Pipeline phải biết realm đã tồn tại hay chưa, thao tác có được ghi đè không và làm thế nào để chứng minh trạng thái đích đúng sau khi import.

Trong Kubernetes, những lựa chọn thường gặp là startup import, một Job dùng công cụ import hoặc tài nguyên import do Operator cung cấp ở phiên bản tương ứng. Mỗi lựa chọn có vòng đời, điều kiện vận hành và hành vi xung đột khác nhau.

Bài học thuộc chương **Triển khai Kubernetes**, tập trung vào bootstrap realm an toàn và có thể kiểm chứng, cùng ranh giới giữa import ban đầu với cập nhật realm đang chạy. Nội dung phục vụ nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Chọn rõ bootstrap hay cập nhật

**Bootstrap** là tạo trạng thái ban đầu khi realm chưa có. **Cập nhật** là thay đổi một realm đã được sử dụng, có người dùng, client, quyền, credential và phiên liên quan.

| Nhu cầu | Hướng phù hợp cần đánh giá |
|---|---|
| Tạo realm mới trong môi trường mới | Startup import hoặc cơ chế import được hỗ trợ |
| Tạo realm mới bằng pipeline riêng | Job/import resource theo quy trình phiên bản |
| Sửa redirect URI hoặc role của realm hiện hữu | Admin API/công cụ quản lý cấu hình có kiểm soát phạm vi |
| Chuyển một realm sang triển khai khác | Export/import với kế hoạch dữ liệu, credential và issuer |
| Phục hồi database bị hỏng | Backup/restore; import realm không tự thay thế quy trình này |

Một quy trình dùng chung cho mọi hàng trong bảng bằng cách luôn ghi đè realm có thể tạo rủi ro lớn. Cần chọn thao tác theo mục tiêu, không theo việc lệnh nào dễ chạy nhất trong CI.

## 2. Startup import có ý nghĩa gì?

Trong mô hình được Keycloak hỗ trợ, server có thể đọc file realm ở thư mục import khi khởi động với tùy chọn tương ứng, ví dụ:

```text
start --optimized --import-realm
```

Ví dụ giả định image đã được chuẩn bị đúng để chạy optimized. Các file phải đúng định dạng/quy ước mà phiên bản yêu cầu, thường được đặt dưới thư mục import tương ứng của server.

Startup import thường phục vụ tạo realm chưa tồn tại. Nếu realm đã có, hành vi bỏ qua không đồng nghĩa dữ liệu hiện hữu được cập nhật theo file mới.

### Ba hệ quả quan trọng

1. Thay ConfigMap rồi restart chưa chứng minh realm đã thay đổi.
2. Job/pod exit thành công hoặc server ready chưa chứng minh nội dung file đã được áp dụng.
3. Xóa file import sau bootstrap không tự xóa realm trong database.

Cần coi startup import là một bước khởi tạo có hậu điều kiện, không mặc định là một reconciler.

## 3. Ví dụ đầu vào không chứa credential thật

Một ConfigMap có thể chứa cấu hình công khai đã được kiểm tra. Ví dụ tối giản sau tạo một realm và public client dùng authorization code với PKCE theo tính năng phiên bản hỗ trợ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: learning-realm-bootstrap
  namespace: iam
data:
  learning-realm.json: |
    {
      "realm": "learning",
      "enabled": true,
      "registrationAllowed": false,
      "clients": [
        {
          "clientId": "practice-web",
          "enabled": true,
          "protocol": "openid-connect",
          "publicClient": true,
          "standardFlowEnabled": true,
          "implicitFlowEnabled": false,
          "directAccessGrantsEnabled": false,
          "serviceAccountsEnabled": false,
          "redirectUris": [
            "https://practice.example.com/oidc/callback"
          ],
          "webOrigins": [
            "https://practice.example.com"
          ],
          "attributes": {
            "pkce.code.challenge.method": "S256"
          }
        }
      ]
    }
```

Đây là ví dụ về cấu trúc và phạm vi bootstrap, không phải realm production hoàn chỉnh. Chính sách MFA, phiên, đăng ký/khôi phục, role, mapper và những cấu hình khác cần được thiết kế theo hệ thống thật.

Client public không thể giữ client secret bằng cách nhúng vào trình duyệt. Ví dụ không chứa secret không có nghĩa mọi client đều nên đổi thành public; confidential client cần cơ chế xác thực phù hợp và quy trình cấp credential riêng.

### Mount đầu vào để startup import

Đoạn cấu hình workload minh họa:

```yaml
args:
  - start
  - --optimized
  - --import-realm

volumeMounts:
  - name: realm-bootstrap
    mountPath: /opt/keycloak/data/import
    readOnly: true

volumes:
  - name: realm-bootstrap
    configMap:
      name: learning-realm-bootstrap
```

Database, hostname, secret runtime, security context và network được cấu hình riêng. Cần kiểm tra path/quy ước file với phiên bản đang dùng và bảo đảm mount không che artifact hoặc dữ liệu runtime khác ngoài ý định.

## 4. ConfigMap không dành cho export chứa bí mật

Một file realm có thể chứa client secret, credential người dùng, secret identity provider hoặc cấu hình khóa tùy nguồn tạo. Không đưa export production thô vào ConfigMap hoặc Git rồi chỉ đổi hostname.

Các nhóm dữ liệu cần tách:

| Nhóm | Cách quản lý cần đánh giá |
|---|---|
| Cấu hình không bí mật | Kho cấu hình có review, artifact/version rõ |
| Secret client/provider | Secret manager và quy trình cấp giá trị vào đúng nơi |
| Credential người dùng | Không dùng tài khoản thật như dữ liệu mẫu; xử lý theo mục tiêu di chuyển được kiểm soát |
| Khóa ký | Quản lý theo key provider/trust; không tạo bản sao ngoài ý định |
| Dữ liệu test | Dữ liệu tổng hợp và vòng đời riêng |

Một Kubernetes Secret cũng cần quyền đọc, mã hóa lưu trữ và chính sách truy cập phù hợp. Đổi loại resource từ ConfigMap sang Secret không tự giải quyết mọi vấn đề của một export nhạy cảm.

### Render template có thể tạo artifact bí mật

Nếu pipeline thay placeholder bằng secret rồi ghi JSON, file kết quả trở thành dữ liệu nhạy cảm. Phải bảo vệ cả workspace, log, cache và artifact CI, không chỉ object cuối.

Không giả định mọi cú pháp template được Keycloak tự thay. Phân biệt khả năng thay biến mà phiên bản hỗ trợ với bước render của công cụ bên ngoài, rồi kiểm thử giá trị cuối mà không in secret.

## 5. Công cụ CLI import trong Job

Một Job có thể điều phối thao tác import riêng, nhưng nó vẫn là một process truy cập và thay đổi database Keycloak. Kubernetes Job không tự làm thao tác an toàn với hệ đang phục vụ.

Ví dụ lệnh biểu thị ý định không ghi đè realm hiện hữu trong phiên bản có tùy chọn tương ứng:

```text
/opt/keycloak/bin/kc.sh import
  --dir /work/realm-import
  --override=false
```

Khi chuyển thành `args`, các dòng trên là các tham số cho cùng lệnh, không phải những lệnh độc lập. Cần chuẩn bị cấu hình database, image và điều kiện startup của công cụ theo phiên bản.

### Điều kiện vận hành

- Xác minh quy trình offline import và yêu cầu dừng/điều phối các node theo hướng dẫn phiên bản.
- Không chạy một Job ghi đè trực tiếp lên realm đang phục vụ chỉ vì có thể mở kết nối database.
- Chọn rõ hành vi skip/override, không dựa vào mặc định.
- Bảo vệ credential database và file input trong Job.
- Xác định quyền, timeout và cách lưu kết quả mà không làm lộ bí mật.
- Không dùng Job import để tự chỉnh schema hoặc bỏ qua migration.

Với mục tiêu cập nhật nhỏ trong realm đang hoạt động, Admin API/công cụ cấu hình thường có phạm vi phù hợp hơn một lần import toàn realm.

## 6. Operator và import resource

Một Operator Keycloak có thể cung cấp resource nhập realm theo phiên bản/CRD tương ứng. Khi chọn hướng này, cần kiểm tra:

- Operator và CRD có tương thích với phiên bản Keycloak không.
- Resource tham chiếu đúng deployment đích bằng cách nào.
- Nó chỉ tạo realm chưa tồn tại hay có hỗ trợ cập nhật nào khác.
- Status phản ánh điều kiện nào và cách quan sát lỗi.
- Xóa/chỉnh import resource có ảnh hưởng gì tới realm đã tạo.
- Secret và placeholder được xử lý theo cơ chế nào.

Không coi việc chỉnh một trường trong import resource chắc chắn sẽ cập nhật realm đã tồn tại. Semantics phải dựa trên controller thật.

Nếu Operator quản lý workload/job con, tránh sửa tay các resource do nó sở hữu rồi coi thay đổi sẽ bền. Sửa đầu vào được hỗ trợ và kiểm chứng reconcile.

## 7. Điều phối để không có nhiều bên cùng import

Nhiều replica có thể cùng khởi động, pipeline có thể bị chạy lại và một GitOps controller có thể tạo lại Job. Cần biết ai có quyền khởi tạo realm và khi nào.

Không tự suy rằng hành vi “realm có rồi thì skip” là đủ để mọi trường hợp nhiều importer đồng thời trở nên đúng. Cần kiểm thử cơ chế khóa/phối hợp của phiên bản và thiết kế orchestration phù hợp.

Các hướng điều phối có thể gồm:

- Một bước bootstrap được chạy trước khi mở traffic theo quy trình hỗ trợ.
- Một pipeline/controller có danh tính và quyền sở hữu rõ.
- Trạng thái thực thi gắn với môi trường và phiên bản input.
- Ngăn hai đợt phát hành cùng sửa một đích ngoài thiết kế.

Không tạo một khóa tự chế chỉ trong filesystem của một pod rồi cho rằng các Job khác cũng nhìn thấy nó.

### Job retry cần được thiết kế

Một lỗi kết nối hoặc Job timeout không chứng minh không có dữ liệu nào đã được ghi. Không tự retry bằng chế độ overwrite để “chắc chắn áp dụng”.

Trước khi thử lại, xác định trạng thái realm và hậu điều kiện. Tùy thao tác, cần kiểm chứng transaction/đơn vị import và kế hoạch xử lý trạng thái còn lại thay vì giả định toàn bộ import luôn là một giao dịch duy nhất.

## 8. Pipeline theo trạng thái mong đợi

```mermaid
flowchart TD
    INPUT[Input đã review và không chứa secret ngoài thiết kế] --> VALIDATE[Kiểm tra cấu trúc, chính sách, phiên bản]
    VALIDATE --> TARGET[Xác minh đúng môi trường và realm đích]
    TARGET --> EXISTS{Realm đã tồn tại?}
    EXISTS -->|Chưa| IMPORT[Import bằng cơ chế đã chọn]
    EXISTS -->|Có| VERIFY[Đọc và kiểm chứng trạng thái hiện tại]
    IMPORT --> VERIFY
    VERIFY --> MATCH{Đạt hậu điều kiện?}
    MATCH -->|Có| DONE[Hoàn tất với bằng chứng]
    MATCH -->|Không| HOLD[Dừng thay đổi phụ thuộc; xử lý bằng kế hoạch rõ]
```

Nếu realm đã tồn tại nhưng khác cấu hình mong đợi, pipeline không nên tự chuyển sang overwrite. Nó cần một thay đổi có chủ đích, chẳng hạn cập nhật tài nguyên cụ thể qua API, kèm review và kiểm thử.

### Những kiểm tra trước import

- JSON hợp lệ và có đúng realm dự kiến.
- Không có credential thật hoặc dữ liệu cá nhân ngoài phạm vi.
- Redirect URI, origin và endpoint trỏ đúng môi trường.
- Không bật grant hoặc role đặc quyền ngoài chính sách.
- Provider/theme/feature mà input tham chiếu có trong image và được hỗ trợ.
- Không trỏ database hoặc integration về production khi đích là test.
- Có kế hoạch issuer và khóa khi đây là di chuyển authority.

Kiểm tra cấu trúc không tự chứng minh chính sách an toàn. Một JSON hợp lệ vẫn có thể cấp role quá rộng hoặc chứa callback ngoài quyền kiểm soát.

## 9. Hậu điều kiện quan trọng hơn exit code

Sau import, cần đọc trạng thái đích bằng cơ chế được phép và xác minh những điểm có ý nghĩa:

| Hậu điều kiện | Ví dụ bằng chứng |
|---|---|
| Đúng realm | Realm đích tồn tại, enabled theo ý định |
| Đúng client | Client ID, loại client và các flow được bật/tắt đúng |
| Đúng đích tin cậy | Redirect URI, origin, logout URL khớp tập được chọn |
| Đúng quyền | Role/group/scope và service account theo thiết kế |
| Đúng provider | Cấu hình/tham chiếu hợp lệ, không kết nối nhầm môi trường |
| Đúng issuer | Discovery và token mới phản ánh địa chỉ chuẩn |
| Flow hoạt động | Login/token/MFA đại diện thành công và trường hợp bị cấm bị từ chối |

Một marker phiên bản có thể hỗ trợ truy vết, nhưng không thay thế kiểm tra cấu hình quan trọng. Marker có thể bị sửa riêng hoặc tồn tại dù một phần thao tác chưa hoàn tất.

Cũng không so khớp toàn bộ response API thô với JSON đầu vào một cách máy móc. Server có thể sinh ID/default và có trường nhạy cảm bị che. Chọn những hậu điều kiện được kiểm chứng ổn định theo phiên bản.

## 10. Cập nhật realm hiện hữu bằng thay đổi có phạm vi

Khi realm đã được sử dụng, thay một callback hoặc role cần xét những client/người dùng đang hoạt động. Cơ chế cập nhật nên biết tài nguyên đích và chỉ thay phạm vi đã chọn.

Ví dụ:

- Thêm một redirect URI đã được review.
- Thu hồi role không cần của một service account.
- Chỉnh chính sách phiên hoặc required action theo kế hoạch.
- Vô hiệu một identity provider sau khi xử lý dependency.

Không dùng một bản realm JSON cũ để ghi đè mọi thứ chỉ vì nó chứa trường cần sửa. Nó có thể làm mất thay đổi được thực hiện sau đó hoặc khôi phục credential/quyền đã bị thu hồi.

### Checksum annotation không biến import thành cập nhật

Một annotation chứa checksum có thể làm workload rollout khi ConfigMap thay đổi. Nhưng nếu startup importer bỏ qua realm hiện hữu, rollout chỉ chạy lại bước skip.

Helm hook, Job tên mới hoặc một controller chạy lại cũng không tự thay đổi semantics của công cụ import. Cần chọn cơ chế cập nhật thật sự phù hợp.

## 11. Danh tính pipeline và quyền truy cập

Tự động hóa import/cấu hình có thể thay đổi miền tin cậy. Danh tính thực thi cần quyền phù hợp với phương pháp:

- Job dùng CLI/database cần credential và quyền database theo quy trình được hỗ trợ.
- Automation dùng Admin API cần quyền quản trị đúng phạm vi, không mặc nhiên toàn quyền.
- Operator/controller cần RBAC theo tài nguyên thực sự quản lý.

Không dùng một tài khoản quản trị cá nhân chung cho mọi pipeline. Không giữ credential bootstrap đặc quyền trong tất cả replica nếu chỉ cần cho một giai đoạn.

Cũng phải kiểm soát ai sửa được JSON/template, ConfigMap, Job và image. Người thay được input import có thể cấp thêm client/role hoặc đổi quan hệ tin cậy mà không cần trực tiếp dùng giao diện quản trị.

## 12. Tách bootstrap realm với bootstrap quản trị server

Tạo tài khoản quản trị ban đầu của server và import một realm nghiệp vụ là hai nhiệm vụ khác nhau. Không nhúng một tài khoản toàn quyền lâu dài vào mọi file realm mẫu để làm cho pipeline dễ đăng nhập.

Nếu phiên bản cung cấp cơ chế bootstrap admin, dùng đúng vòng đời được hỗ trợ, bảo vệ credential và xử lý truy cập tạm theo kế hoạch sau khi hệ thống đã được thiết lập.

Realm nghiệp vụ cũng không nên chứa tài khoản/mật khẩu mẫu có thể đoán được khi triển khai production. Dữ liệu đào tạo/test cần được phân tách theo môi trường.

## 13. Failure, rollback và cleanup

### Khi import thất bại

Giữ artifact/bằng chứng cần điều tra ở nơi được bảo vệ. Kiểm tra đúng môi trường, lỗi định dạng, dependency, quyền, phiên bản và trạng thái đã ghi trước khi chạy lại.

Không in toàn bộ JSON chứa secret trong error log. Một lỗi import có thể làm dữ liệu nhạy cảm xuất hiện trong stack trace hoặc output công cụ nếu không quản lý phù hợp.

### Khi cần hoàn tác

Hoàn tác một realm mới chưa dùng khác với hoàn tác realm đã có người dùng/phiên/dữ liệu mới. Chọn thao tác theo trạng thái thực tế, không mặc định xóa realm rồi tạo lại.

Import/export không thay thế full backup. Nếu thay đổi có rủi ro dữ liệu, cần chiến lược backup/restore và khả năng phục hồi phù hợp, bao gồm những thay đổi thu hồi bảo mật phải được giữ.

### Cleanup artifact và resource

Job log, file render và volume tạm có retention rõ. Xóa ConfigMap/Job hoặc import resource không tự chứng minh realm trong database đã bị xóa; ngược lại, GitOps prune không nên vô tình thực hiện một hành vi xóa dữ liệu chưa được chủ định.

Ghi rõ vòng đời tài nguyên Kubernetes và vòng đời realm là hai lớp khác nhau.

## 14. Ma trận kiểm thử tự động hóa

| Tình huống | Kết quả mong đợi |
|---|---|
| Realm chưa tồn tại | Được tạo và đạt hậu điều kiện |
| Chạy lại cùng input | Không tạo bản sao; trạng thái được kiểm chứng |
| Input đổi nhưng realm đã tồn tại | Không báo đã cập nhật nếu importer chỉ skip |
| Input chứa callback ngoài chính sách | Pipeline chặn trước khi áp dụng |
| JSON sai hoặc provider không có | Thất bại rõ, không tiếp tục những bước phụ thuộc như thể thành công |
| Hai lần thực thi gần nhau | Không tạo xung đột ngoài cơ chế đã thiết kế |
| Job timeout hoặc kết nối mất | Kiểm tra trạng thái trước khi retry; không tự overwrite |
| Secret không được cấp | Lỗi có kiểm soát, không in giá trị nhạy cảm |
| Import staging | Không gọi provider/database production ngoài ý định |
| Pod restart sau bootstrap | Realm còn đúng, không dựa vào việc import chạy lại để giữ cấu hình |
| Xóa resource import | Hành vi dữ liệu phù hợp semantics đã xác minh |
| Nâng cấp image/Operator | Định dạng, tùy chọn và hậu điều kiện tiếp tục đúng |

Thử cả đường được phép và bị cấm. Chỉ đăng nhập bằng admin không đủ chứng minh một client public có PKCE, redirect URI và role đúng.

## 15. Chẩn đoán lỗi thường gặp

### File có trong pod nhưng realm không xuất hiện

Kiểm tra đúng thư mục/tên file, JSON, tùy chọn startup, mount và log có mục tiêu. Xác minh process đang dùng image/args nào sau controller mutation.

### Đổi JSON nhưng realm không đổi

Đầu tiên kiểm tra realm đã tồn tại và importer có skip không. Nếu vậy, dùng quy trình cập nhật phù hợp; không xóa realm chỉ để buộc startup import chạy lại.

### Pipeline xanh nhưng client thiếu cấu hình

Exit code có thể chỉ phản ánh bước đã hoàn tất hoặc realm bị bỏ qua. Bổ sung hậu điều kiện tài nguyên/flow và dừng phát hành phụ thuộc khi chưa đạt.

### Import test gửi email hoặc gọi IdP production

Đầu vào còn chứa địa chỉ/credential thật hoặc mạng chưa được cách ly. Chặn đường không cần trước khi chạy, làm sạch input và kiểm tra lại phụ thuộc.

### Job mới làm realm cũ mất thay đổi

Kiểm tra tùy chọn override và artifact đã dùng. Một bản export cũ không phải nguồn cấu hình mong đợi hợp lệ cho mọi thời điểm.

### Operator liên tục tạo lại resource con

Kiểm tra mô hình ownership/reconcile. Thay đổi ở đầu vào được hỗ trợ thay vì sửa tay Job/Deployment do controller quản lý.

## 16. Ví dụ quy trình cho nền tảng học tập

Một nền tảng muốn tạo realm `learning` trong những môi trường mới. Nhóm lưu cấu hình không bí mật đã review và quản lý secret/provider riêng theo môi trường.

Pipeline thực hiện:

1. Kiểm tra JSON, tập grant, callback và origin.
2. Xác nhận đúng database/deployment đích.
3. Dùng một cơ chế bootstrap có điều phối theo phiên bản đã chọn.
4. Đọc lại realm/client và thực hiện token/login test đại diện.
5. Ghi nhận phiên bản artifact cùng bằng chứng, không lưu token/secret.

Sau vài tháng, nhóm cần thêm callback mới. Họ không chỉ sửa ConfigMap rồi restart vì realm đã tồn tại. Thay đổi được áp dụng bằng công cụ/API quản lý tài nguyên có phạm vi và được kiểm chứng lại.

Trong diễn tập, một lần chạy lại gặp realm có sẵn nhưng khác cấu hình. Pipeline đánh dấu chưa đạt hậu điều kiện thay vì báo thành công từ bước skip. Điều này ngăn phát hành ứng dụng phụ thuộc vào một callback thực tế chưa được đăng ký.

## 17. Tiêu chí hoàn thành

Một quy trình import realm tự động có đủ cơ sở vận hành khi:

- Mục tiêu bootstrap, cập nhật hay di chuyển được phân biệt rõ.
- Công cụ và hành vi skip/override được xác nhận theo phiên bản.
- Input có nguồn, review và không mang secret/dữ liệu thật ngoài ý định.
- Điều phối tránh nhiều bên sửa cùng đích ngoài cơ chế hỗ trợ.
- Credential và quyền pipeline được giới hạn theo nhiệm vụ.
- Hậu điều kiện kiểm chứng cấu hình cùng flow, không chỉ exit code/readiness.
- Retry/rollback không ghi đè hoặc xóa dữ liệu tùy tiện.
- Resource Kubernetes và realm có vòng đời được quản lý riêng.

Import tự động hữu ích khi biến một trạng thái ban đầu đã chọn thành kết quả có thể kiểm chứng. Độ tin cậy của quy trình đến từ việc biết khi nào được tạo, khi nào phải bỏ qua và khi nào cần một thay đổi cấu hình riêng có chủ đích.