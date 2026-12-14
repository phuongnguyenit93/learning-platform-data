# Tránh dùng chung tài khoản đặc quyền cho nhiều đội hoặc môi trường

Trong pipeline CI/CD, một tài khoản đặc quyền dùng chung có thể xuất hiện ở nhiều nơi: một tài khoản quản trị repository được cả nhóm sử dụng, một service account dùng chung cho tất cả workflow, một khóa cloud có quyền trên cả staging lẫn production hoặc một mật khẩu triển khai được lưu trong nhiều secret store. Cách làm này có vẻ thuận tiện vì dễ cấu hình và ít tài khoản phải quản lý. Nhưng khi nhiều người, nhiều đội hoặc nhiều môi trường cùng sử dụng một danh tính, tổ chức khó biết ai đã thực hiện hành động, khó giới hạn quyền theo công việc và khó thu hồi quyền mà không làm gián đoạn các hệ thống khác.

Nếu một runner hoặc workflow bị xâm nhập, credential dùng chung có thể mở đường sang nhiều repository, registry hoặc môi trường. Nếu một thành viên rời nhóm, việc đổi mật khẩu hoặc khóa có thể ảnh hưởng đến tất cả workload đang dùng chung. Nếu log chỉ ghi một service account chung, nhóm điều tra không thể xác định chính xác workload nào đã truy cập tài nguyên và hành động bắt nguồn từ yêu cầu nào.

Nguyên tắc cần áp dụng là mỗi con người và mỗi workload phải có danh tính có thể truy vết, với phạm vi quyền phù hợp cho nhiệm vụ và môi trường. Tài khoản đặc quyền không nên được chia sẻ giữa nhiều đội hoặc dùng chung cho development, staging và production. Với pipeline, ưu tiên workload identity ngắn hạn được ràng buộc với repository, workflow, ref và environment; khi cần tài khoản dịch vụ lâu dài, hãy tách theo workload, giới hạn scope và có chủ sở hữu rõ ràng.

Bài học này trình bày cách thiết kế danh tính đặc quyền cho pipeline CI/CD, phân biệt tài khoản con người với danh tính máy, cô lập quyền giữa các đội và môi trường, quản lý vòng đời credential và lưu bằng chứng kiểm toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao tài khoản đặc quyền dùng chung làm suy yếu khả năng truy vết, giới hạn thiệt hại và thu hồi quyền.
- Phân biệt tài khoản người dùng, service account, workload identity, runner identity và tài khoản khẩn cấp.
- Thiết kế danh tính riêng theo đội, workload, repository, job và môi trường theo mức rủi ro.
- Áp dụng quyền tối thiểu, federation, token ngắn hạn, PAM/JIT và quản lý secret an toàn.
- Xây dựng quy trình sở hữu, cấp quyền, xoay vòng, thu hồi và rà soát tài khoản đặc quyền.
- Lập kế hoạch chuyển đổi khỏi credential dùng chung mà không làm gián đoạn phát hành.
- Kiểm tra log để xác định principal thực sự truy cập registry, cloud API hoặc môi trường triển khai.

## 1. Vì sao tài khoản đặc quyền dùng chung là rủi ro

### Mất khả năng quy trách nhiệm

Một danh tính dùng chung không thể hiện đầy đủ người hoặc workload nào đã thực hiện hành động. Nếu nhiều kỹ sư đăng nhập bằng cùng một tài khoản quản trị hoặc nhiều workflow cùng dùng một access key, log ở hệ thống đích chỉ ghi nhận principal chung đó.

Điều này gây khó khăn cho các câu hỏi kiểm toán:

- Ai đã thay đổi cấu hình branch protection?
- Workflow nào đã đọc secret hoặc lấy token cloud?
- Đội nào đã ghi artifact vào registry?
- Job nào đã triển khai phiên bản đang chạy ở production?
- Ai cần bị thu hồi quyền sau khi chuyển nhóm hoặc rời tổ chức?

Tên người bấm nút Run không thay thế được danh tính mà API đích đã xác thực. Một người có thể khởi chạy pipeline, nhưng job thực tế sử dụng credential của service account. Cần lưu cả initiator và workload principal, đồng thời liên kết chúng với run ID, commit, artifact digest và môi trường.

### Mở rộng phạm vi ảnh hưởng khi credential bị lộ

Credential dùng chung thường tích lũy quyền theo thời gian vì nhiều nhóm bổ sung quyền cho các công việc khác nhau. Một khóa ban đầu chỉ cần đọc artifact có thể được cấp thêm quyền ghi registry, đọc secret hoặc triển khai production. Nếu khóa đó được sao chép vào nhiều runner, repository hoặc biến môi trường, việc thu hồi sẽ phức tạp.

Khi credential bị lộ, phạm vi thiệt hại phụ thuộc vào tất cả tài nguyên mà credential có thể truy cập, không chỉ workload nơi nó được phát hiện. Một khóa dùng chung cho nhiều môi trường có thể khiến sự cố ở nhánh thử nghiệm ảnh hưởng đến production. Một tài khoản quản trị dùng chung cho nhiều đội có thể biến một máy trạm bị xâm nhập thành điểm truy cập cho nhiều hệ thống.

### Thu hồi và thay đổi trở nên khó khăn

Khi một người rời nhóm, đổi nhiệm vụ hoặc nhà cung cấp bị thay thế, tổ chức cần xác định mọi nơi credential được sử dụng. Với tài khoản dùng chung, không thể thu hồi riêng quyền của một cá nhân mà không ảnh hưởng những người còn lại. Thay đổi mật khẩu có thể làm hỏng lịch phát hành hoặc job chạy theo lịch nếu chưa tìm được tất cả nơi lưu credential.

Danh tính riêng giúp thu hồi theo đúng principal, còn credential ngắn hạn giảm số lượng nơi phải cập nhật khi xoay vòng.

### Không thể áp dụng đặc quyền tối thiểu

Các workload khác nhau có nhu cầu khác nhau. Job build cần đọc mã và ghi artifact vào vùng build. Job scan có thể chỉ cần đọc artifact. Job deploy cần quyền cập nhật một dịch vụ trong một môi trường. Nếu tất cả dùng chung một tài khoản có quyền quản trị rộng, mỗi job đều nhận được nhiều quyền hơn mức cần thiết.

Tài khoản dùng chung cũng làm mờ ranh giới giữa đội sở hữu ứng dụng, đội vận hành nền tảng và đội bảo mật. Không ai chịu trách nhiệm rõ ràng về phạm vi quyền và việc rà soát định kỳ.

### Bảng tổng hợp rủi ro

| Rủi ro | Hệ quả | Biện pháp chính |
|---|---|---|
| Nhiều người dùng cùng principal | Không quy trách nhiệm được hành động | Tài khoản cá nhân, MFA và log actor riêng |
| Nhiều workflow dùng chung một khóa | Một job bị xâm nhập có thể ảnh hưởng các job khác | Workload identity riêng theo job/repository/environment |
| Credential có quyền trên nhiều môi trường | Sự cố ở môi trường thấp có thể lan sang production | Tách role, trust policy, secret và tài nguyên theo môi trường |
| Không biết mọi nơi credential được lưu | Thu hồi không đầy đủ, credential cũ tiếp tục hoạt động | Inventory, owner và quy trình xoay vòng có kiểm chứng |
| Quyền tích lũy theo nhu cầu nhiều đội | Phạm vi quyền lớn hơn công việc thực tế | Role riêng, scope hẹp và rà soát định kỳ |
| Log chỉ ghi tài khoản chung | Điều tra không xác định được workload và người chịu trách nhiệm | Ghi initiator, workload principal, run ID và hành động đích |

## 2. Phân biệt các loại danh tính

Không phải mọi tài khoản không gắn với con người đều giống nhau. Hãy xác định rõ danh tính đại diện cho ai hoặc workload nào và nó được phép làm gì.

| Loại danh tính | Đại diện cho | Cách quản lý phù hợp |
|---|---|---|
| Tài khoản người dùng | Một cá nhân cụ thể | Danh tính riêng, MFA, quyền theo nhóm và thu hồi khi thay đổi nhân sự |
| Tài khoản quản trị đặc quyền | Một cá nhân thực hiện công việc quản trị | Tách khỏi tài khoản làm việc hàng ngày; dùng PAM/JIT, MFA mạnh và log phiên |
| Service account | Một dịch vụ hoặc tích hợp cụ thể | Chủ sở hữu, mục đích, scope, credential riêng và lịch rà soát |
| Workload identity | Một job, workload hoặc môi trường đang chạy | Federation hoặc token ngắn hạn; ràng buộc theo claim của workload |
| Runner identity | Máy runner hoặc agent đăng ký và nhận việc | Chỉ quyền cần thiết để giao tiếp với control plane; không mặc định kế thừa quyền deploy |
| Break-glass identity | Quy trình ứng cứu khẩn cấp | Cất giữ và giám sát riêng, kích hoạt có kiểm soát, thời hạn ngắn và hậu kiểm |

### Tài khoản người dùng phải gắn với cá nhân

Không dùng một tài khoản quản trị chung cho cả đội. Mỗi người cần danh tính riêng để xác thực, phê duyệt, truy cập hệ thống và thực hiện thao tác quản trị. Nếu một người cần quyền cao, hãy cấp role đặc quyền riêng hoặc kích hoạt quyền tạm thời theo quy trình; không chia sẻ mật khẩu của tài khoản quản trị giữa các thành viên.

Tài khoản làm việc hàng ngày nên có quyền cơ bản. Thao tác nhạy cảm như sửa IAM, branch protection, runner group hoặc environment protection cần xác thực mạnh và quyền quản trị được kích hoạt riêng.

### Service account phải đại diện cho một workload cụ thể

Một service account không nên có tên chung như `ci-admin` rồi được dùng bởi mọi repository và đội. Tên và metadata nên cho biết mục đích, owner, workload và môi trường. Ví dụ, một danh tính đọc package của dịch vụ thanh toán ở staging có thể tách khỏi danh tính ghi image phát hành của dịch vụ đó ở production.

Nếu một service account được nhiều workflow sử dụng vì lý do kỹ thuật, hãy đánh giá xem các workflow có cùng chủ sở hữu, cùng mức tin cậy, cùng phạm vi tài nguyên và cùng vòng đời hay không. Nếu không, cần tách danh tính. Khi chưa thể tách ngay do giới hạn nền tảng, ghi nhận ngoại lệ, giảm scope, giới hạn nơi sử dụng, giám sát từng lần gọi và đặt thời hạn chuyển đổi.

### Workload identity nên gắn với ngữ cảnh chạy

Workload identity được cấp dựa trên bằng chứng từ hệ thống CI hoặc identity provider. Trust policy có thể ràng buộc token với:

- Nhà phát hành token (issuer) đáng tin cậy.
- Audience đúng dịch vụ đích.
- Tổ chức và repository cụ thể.
- Ref hoặc nhánh được bảo vệ.
- Workflow hoặc reusable workflow đã được phê duyệt.
- Environment như staging hoặc production.
- Các claim khác cần thiết để phân biệt job.

Một token chỉ được cấp khi workload chứng minh đúng ngữ cảnh. Không dùng một trust rule quá rộng như “mọi repository trong tổ chức” nếu công việc chỉ cần một repository. Không để branch hoặc input do người dùng tùy ý chọn tự quyết định môi trường production.

## 3. Tách danh tính theo đội và môi trường

### Ranh giới giữa các đội

Mỗi đội sở hữu dịch vụ cần có quyền đối với tài nguyên mà đội đó chịu trách nhiệm. Một đội không nên dùng credential có quyền quản trị trên repository hoặc cloud account của đội khác chỉ vì cả hai cùng chạy trên một nền tảng CI.

Có thể tổ chức theo mô hình:

- Nhóm nền tảng quản lý control plane, runner platform và các mẫu workflow được bảo vệ.
- Nhóm ứng dụng có quyền trên repository, artifact và dịch vụ thuộc phạm vi sở hữu.
- Nhóm bảo mật quản lý policy, security gate, secret policy và kiểm tra ngoại lệ.
- Nhóm phát hành hoặc vận hành có quyền triển khai theo môi trường đã được phê duyệt.

Các nhóm có thể chia sẻ nền tảng hoặc công cụ, nhưng danh tính thực thi và quyền truy cập tài nguyên cần được giới hạn theo owner. Một job của đội A không nên có thể dùng credential của đội B chỉ bằng cách thay tham số workflow.

### Ranh giới giữa development, staging và production

Tách môi trường phải được thực hiện ở lớp danh tính và tài nguyên, không chỉ ở tên biến. Ví dụ:

| Môi trường | Danh tính đề xuất | Quyền điển hình | Giới hạn |
|---|---|---|---|
| Development | Workload identity của job dev | Build, test, ghi artifact dev hoặc triển khai sandbox | Không đọc secret production, không ghi registry phát hành |
| Staging | Workload identity của job staging | Đọc artifact đã build, triển khai dịch vụ staging | Không sửa production; quyền chỉ giới hạn trong tài nguyên staging |
| Production | Workload identity của deploy job production | Triển khai artifact đã xác minh vào dịch vụ production cụ thể | Chỉ cấp sau security gate và approval; không dùng cho build/test |
| Security scanning | Identity chỉ đọc artifact và metadata cần thiết | Đọc source/artifact, gửi kết quả scan | Không có quyền deploy hoặc sửa registry phát hành |
| Artifact publishing | Identity ghi artifact vào repository được chỉ định | Ghi package/image theo namespace cụ thể | Không có quyền quản trị registry hoặc triển khai cloud |

Không tái sử dụng cùng một access key giữa staging và production. Không dùng chung secret tên CLOUD_ADMIN_TOKEN cho mọi job. Nếu nền tảng hỗ trợ role riêng theo môi trường, hãy cấu hình trust policy và audience riêng, đồng thời yêu cầu environment protection cho production.

### Ví dụ sơ đồ phân tách

```mermaid
flowchart TB
    subgraph DEV["Development"]
      D["Build/test workload identity"] --> DR["Dev artifact registry"]
      D --> DS["Dev resources"]
    end
    subgraph STG["Staging"]
      S["Staging deploy identity"] --> SR["Verified artifact read"]
      S --> SS["Staging services"]
    end
    subgraph PROD["Production"]
      P["Production deploy identity"] --> PR["Approved artifact read"]
      P --> PS["Production services"]
    end
    G["Security gate + approval"] --> P
    D -. "No production trust" .-> P
    S -. "No production role" .-> P
```

Sơ đồ minh họa rằng mỗi môi trường có identity và tài nguyên riêng. Việc artifact được tạo ở development không có nghĩa job build được quyền triển khai production. Artifact phải đi qua xác minh nguồn gốc và cổng phát hành trước khi job production nhận quyền.

## 4. Thiết kế quyền tối thiểu cho danh tính đặc quyền

### Tách quyền theo hành động

Thay vì một role quản trị tổng hợp, hãy tạo role theo tác vụ:

- Đọc mã nguồn hoặc metadata repository.
- Chạy build và test.
- Đọc dependency hoặc image.
- Ghi artifact vào namespace được chỉ định.
- Ký artifact hoặc phát hành attestation.
- Đọc secret cụ thể trong một job.
- Triển khai một dịch vụ vào một môi trường.
- Quản trị runner hoặc cấu hình pipeline.
- Thay đổi policy IAM hoặc quyền repository.

Mỗi role nên xác định tài nguyên, hành động, điều kiện và thời hạn. Ví dụ, role deploy staging có thể cập nhật một cụm hoặc namespace staging nhưng không được tạo role IAM, sửa policy production hoặc đọc secret của dịch vụ khác.

### Tách build, publish và deploy

Một mẫu tốt là dùng danh tính khác nhau cho các giai đoạn:

1. Build identity đọc source và dependency, tạo artifact.
2. Scan identity đọc artifact và gửi kết quả kiểm tra.
3. Signing/publishing identity ký hoặc ghi artifact sau khi điều kiện build được đáp ứng.
4. Deploy identity đọc artifact theo digest và triển khai vào môi trường được cấp quyền.

Không để job build có sẵn credential deploy production. Nếu script build hoặc dependency bị xâm nhập, kẻ tấn công không thể trực tiếp dùng quyền đó để thay đổi môi trường đích. Quyền ký cũng cần được bảo vệ riêng; không cấp khóa ký dài hạn cho runner xử lý mã chưa tin cậy.

### Ưu tiên token ngắn hạn và federation

Credential dài hạn có thể bị sao chép và tiếp tục sử dụng sau khi workflow kết thúc. Khi nền tảng hỗ trợ, dùng OIDC/workload identity federation để đổi token CI thành credential ngắn hạn cho dịch vụ đích.

Một trust policy an toàn cần kiểm tra issuer, audience và claim cụ thể. Chỉ kiểm tra repository có thể chưa đủ nếu nhiều workflow trong repository có mức tin cậy khác nhau. Với production, nên ràng buộc cả environment, workflow/ref được bảo vệ và điều kiện approval theo khả năng nền tảng.

Không lưu token OIDC hoặc access token đã cấp vào artifact, cache hoặc log. Token cần có thời hạn ngắn, audience đúng dịch vụ và quyền tối thiểu.

### Hạn chế quyền runner

Runner là môi trường thực thi, nhưng danh tính máy runner không nên đồng nhất với danh tính workload. Runner cần quyền tối thiểu để đăng ký, nhận job hoặc tải image. Job bên trong mới được cấp workload identity phù hợp với công việc và điều kiện trust policy.

- Dùng runner tạm thời cho mã chưa tin cậy.
- Tách runner group theo mức độ tin cậy và môi trường.
- Không để runner của job PR truy cập socket hoặc credential quản trị host nếu không cần.
- Không chia sẻ workspace, cache hoặc credential giữa job không tin cậy và job production.
- Xóa dữ liệu nhạy cảm và thu hồi credential khi job kết thúc.
- Giới hạn network egress để giảm khả năng exfiltration.

## 5. Quản lý secret và credential không dùng chung

### Secret cần có owner và phạm vi sử dụng

Mỗi secret cần có owner, mục đích, tài nguyên đích, danh sách principal được phép đọc, thời hạn hoặc chu kỳ xoay vòng và quy trình thu hồi. Secret của môi trường production phải được tách khỏi secret staging và chỉ cấp cho deploy job tương ứng.

Không lưu cùng một secret trong nhiều repository nếu có thể dùng secret manager tập trung với policy theo workload. Việc tập trung lưu trữ không có nghĩa mọi đội đều có quyền đọc mọi secret; policy cần kiểm tra identity và scope.

### Không chia sẻ mật khẩu hoặc khóa API qua nhóm

Không gửi mật khẩu quản trị qua chat, email, wiki hoặc file cấu hình chung. Không sao chép private key hoặc cloud access key vào nhiều runner. Nếu một tích hợp cũ bắt buộc dùng credential tĩnh:

- Tạo credential riêng cho từng workload hoặc tích hợp.
- Cấp quyền nhỏ nhất và giới hạn tài nguyên đích.
- Lưu trong secret manager, chỉ cấp cho job cần dùng.
- Xác định owner và inventory mọi nơi tham chiếu.
- Đặt lịch xoay vòng và kiểm tra khả năng thu hồi.
- Theo dõi sử dụng bất thường và giới hạn network nếu phù hợp.
- Lập kế hoạch thay bằng federation hoặc token ngắn hạn.

Nếu credential đã bị chia sẻ, việc đổi khóa cần có kế hoạch xác định các consumer, triển khai credential mới, xác minh hoạt động rồi thu hồi credential cũ. Không chỉ tạo khóa mới mà để khóa cũ tiếp tục có hiệu lực.

### Tránh credential trong output và cache

Không ghi token vào output để job khác dùng nếu nền tảng có cơ chế cấp danh tính riêng cho từng job. Không đưa secret vào cache hoặc artifact. Không in biến môi trường để debug. Log cần che giá trị nhạy cảm, nhưng biện pháp chính vẫn là giảm số job được phép nhận secret.

## 6. Quản lý vòng đời danh tính đặc quyền

### Tạo và cấp quyền

Khi tạo danh tính mới, cần ghi nhận:

- Tên định danh duy nhất và loại identity.
- Owner chịu trách nhiệm và nhóm liên hệ.
- Workload, repository, job và môi trường được phép sử dụng.
- Tài nguyên, hành động và scope được cấp.
- Nguồn xác thực, issuer, audience và trust condition.
- Thời hạn, cách xoay vòng hoặc cách thu hồi.
- Log và cảnh báo cần bật.
- Ticket hoặc quyết định phê duyệt.

Không tạo tài khoản trước rồi để chủ sở hữu và mục đích được bổ sung sau. Một identity không có owner hoặc không có workload cụ thể thường trở thành credential tồn tại lâu hơn nhu cầu ban đầu.

### Rà soát định kỳ

Rà soát danh tính đặc quyền theo chu kỳ phù hợp với mức rủi ro và mỗi khi có thay đổi lớn:

- Repository chuyển chủ sở hữu.
- Đội hoặc nhân sự thay đổi.
- Workflow được thay thế hoặc ngừng sử dụng.
- Môi trường hoặc tài nguyên đích thay đổi.
- Service account không có hoạt động trong thời gian dài.
- Role được mở rộng hoặc trust policy thay đổi.
- Credential bị nghi ngờ lộ hoặc có dấu hiệu sử dụng bất thường.

Rà soát phải kiểm tra quyền thực tế, không chỉ tên role. So sánh policy hiện tại với mục đích ban đầu và xác định các quyền không còn cần thiết.

### Thu hồi và xoay vòng

Khi workload ngừng hoạt động hoặc người sở hữu thay đổi:

1. Xác định mọi consumer và resource mà identity truy cập.
2. Ngừng cấp token mới hoặc vô hiệu hóa credential cũ.
3. Chuyển workload còn hoạt động sang identity riêng được phê duyệt.
4. Kiểm tra log để xác nhận không còn sử dụng credential cũ.
5. Thu hồi role, secret và trust relationship không còn cần.
6. Cập nhật inventory, owner và tài liệu vận hành.

Với token ngắn hạn, thời gian sống ngắn giúp giảm cửa sổ rủi ro, nhưng vẫn cần thu hồi quyền cấp token nếu trust policy bị lộ hoặc workload không còn đáng tin.

## 7. Tài khoản khẩn cấp và trường hợp chưa thể loại bỏ identity dùng chung

### Break-glass phải là ngoại lệ riêng

Tài khoản khẩn cấp có thể cần thiết khi hệ thống IAM hoặc control plane gặp sự cố. Tuy nhiên, nó phải được tách khỏi tài khoản vận hành hàng ngày và không trở thành credential chung cho các đội.

Một quy trình break-glass nên có:

- Owner và mục đích rõ ràng.
- Lưu giữ credential trong vault hoặc cơ chế bảo vệ tương đương.
- Xác thực mạnh và kiểm soát truy cập nghiêm ngặt.
- Phê duyệt độc lập nếu điều kiện sự cố cho phép.
- Cảnh báo ngay khi được sử dụng.
- Thời hạn kích hoạt ngắn và scope tối thiểu.
- Log bất biến và hậu kiểm sau sự cố.
- Xoay vòng hoặc thay credential sau khi sử dụng nếu có nguy cơ lộ.

Không dùng break-glass để chạy build định kỳ, deploy thường xuyên hoặc thay thế quy trình cấp quyền thông thường.

### Biện pháp bù trừ cho hệ thống cũ

Một số nền tảng hoặc thiết bị cũ chỉ hỗ trợ một tài khoản dịch vụ chung. Nếu chưa thể loại bỏ ngay, cần ghi nhận đây là ngoại lệ có thời hạn và áp dụng biện pháp bù trừ:

- Chỉ một gateway hoặc broker được phép giữ credential; người dùng và runner khác không được biết giá trị thô.
- Xác thực riêng từng người/workload trước gateway và ghi actor ID vào audit log.
- Chỉ cho phép thao tác được định nghĩa trước; không cung cấp shell hoặc quyền tùy ý qua gateway.
- Giới hạn nguồn mạng, tài nguyên và thời gian sử dụng.
- Cảnh báo mỗi lần truy cập, lưu log tập trung và đối chiếu với yêu cầu/ticket.
- Xoay vòng credential theo lịch và sau sự cố.
- Đặt người chịu trách nhiệm, thời hạn ngoại lệ và kế hoạch thay thế.

Một gateway chỉ có giá trị nếu người dùng không thể lấy credential dùng chung từ cấu hình hoặc bộ nhớ của gateway, và gateway kiểm soát được từng hành động. Nếu tất cả thành viên vẫn biết mật khẩu chung, log gateway không đủ để khôi phục tính quy trách nhiệm.

## 8. Ví dụ: tách danh tính deploy staging và production

Giả sử một tổ chức có hai môi trường. Trước đây mọi workflow dùng một cloud access key có quyền triển khai cả staging lẫn production. Khi một pull request thay đổi script build, runner có thể đọc key đó và dùng quyền production dù chỉ đang chạy kiểm tra.

Cách chuyển đổi:

1. Tạo workload identity cho deploy staging và workload identity riêng cho deploy production.
2. Trust policy staging chỉ chấp nhận repository/workflow/ref staging đã định nghĩa; quyền chỉ áp dụng cho tài nguyên staging.
3. Trust policy production chỉ chấp nhận workflow phát hành đã bảo vệ, environment production và các claim cần thiết.
4. Build job chỉ có quyền đọc source/dependency và ghi artifact vào vùng build. Nó không có quyền lấy role deploy.
5. Security scan job chỉ đọc artifact và gửi kết quả. Nó không có quyền sửa registry hoặc môi trường.
6. Deploy job tải artifact theo digest, kiểm tra provenance/chữ ký, yêu cầu approval và sau đó mới nhận token ngắn hạn của môi trường đích.
7. Audit log ghi initiator, workflow identity, run ID, commit SHA, artifact digest, environment và principal thực thi.
8. Sau khi staging và production hoạt động bằng identity mới, thu hồi cloud key cũ và kiểm tra log để xác nhận không còn consumer.

Mẫu workflow minh họa:

```yaml
jobs:
  build:
    permissions:
      contents: read
    steps:
      - run: ./scripts/build.sh

  deploy-staging:
    needs: [build, security-gate]
    environment: staging
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Nhận workload identity staging
        run: ./scripts/deploy-staging-with-oidc.sh

  deploy-production:
    needs: [build, security-gate]
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - name: Nhận workload identity production
        run: ./scripts/deploy-production-with-oidc.sh
```

Đây chỉ là khung minh họa. Trust policy của identity provider phải ràng buộc token staging và production với đúng repository, workflow, ref, audience và environment. Chỉ khai báo id-token: write trong workflow không tự giới hạn quyền ở cloud; giới hạn thực tế nằm trong trust policy và role được cấp tại hệ thống đích.

## 9. Kiểm toán và phát hiện danh tính dùng chung

### Inventory danh tính

Duy trì danh mục identity đặc quyền với các trường:

| Trường | Nội dung |
|---|---|
| Identity ID | Principal hoặc account ID duy nhất |
| Loại | Human admin, service account, workload identity, runner hoặc break-glass |
| Owner | Cá nhân/nhóm chịu trách nhiệm |
| Workload | Repository, workflow, job hoặc dịch vụ sử dụng |
| Môi trường | Development, staging, production hoặc phạm vi khác |
| Scope | Tài nguyên và hành động được phép |
| Credential | Federation, token ngắn hạn, secret tĩnh hoặc key pair |
| Thời hạn | Ngày tạo, hạn sử dụng, lịch review và rotation |
| Bằng chứng | Phê duyệt, policy, log truy cập và kết quả rà soát |

Tìm các dấu hiệu tài khoản dùng chung trong inventory và cấu hình:

- Tên tài khoản chung như admin, deploy, ci-user hoặc automation mà không có owner/workload cụ thể.
- Cùng một secret reference được nhiều repository hoặc environment sử dụng.
- Cùng một cloud role được cấp cho nhiều workflow không liên quan.
- Tài khoản có quyền admin nhưng không có lịch sử phê duyệt hoặc owner.
- Credential dài hạn nằm trong nhiều secret store hoặc runner.
- Service account có quyền trên cả staging và production dù công việc chỉ cần một môi trường.

### Log cần liên kết danh tính và hành động

Mỗi hành động đặc quyền nên có thể truy về:

- Người hoặc hệ thống khởi tạo.
- Workload principal đã được xác thực.
- Token issuer và audience khi phù hợp.
- Repository, workflow revision, run ID và commit SHA.
- Tài nguyên, hành động API và môi trường đích.
- Artifact digest và provenance nếu là hành động phát hành.
- Approval hoặc ticket liên quan.

Đối chiếu log CI với identity provider, secret manager, registry và cloud audit log. Nếu log pipeline nói job A đã deploy nhưng cloud log chỉ thấy service account chung, cần có correlation ID hoặc claim để xác định đúng workload. Bảo vệ log khỏi sửa đổi bởi chính identity đang được giám sát.

## 10. Kế hoạch chuyển đổi khỏi tài khoản dùng chung

Chuyển đổi cần có thứ tự để tránh thu hồi credential đang phục vụ một workload hợp lệ.

1. **Lập inventory:** tìm tài khoản, khóa, secret và role dùng chung; ghi lại mọi consumer và môi trường.
2. **Xếp hạng rủi ro:** ưu tiên credential có quyền production, quyền quản trị, khả năng đọc secret hoặc phạm vi nhiều đội.
3. **Xác định owner:** mỗi identity phải có owner và workload cụ thể. Vô hiệu hóa hoặc đánh dấu những identity không có owner để điều tra.
4. **Thiết kế identity thay thế:** tách theo đội, repository, job và môi trường; ưu tiên federation và token ngắn hạn.
5. **Cấp quyền tối thiểu:** chỉ cấp hành động và tài nguyên cần thiết; kiểm thử ở môi trường thấp trước.
6. **Chuyển workload:** cập nhật workflow và secret reference; xác minh log hệ thống đích ghi principal mới.
7. **Thu hồi credential cũ:** vô hiệu hóa khóa cũ sau khi tất cả consumer hợp lệ đã chuyển; kiểm tra không còn truy cập.
8. **Theo dõi sau chuyển đổi:** cảnh báo lỗi xác thực, quyền vượt scope và workload còn gọi bằng identity cũ.
9. **Cập nhật chính sách:** đưa quy tắc không dùng chung credential vào template workflow, quy trình onboarding và review định kỳ.

Không nên xóa hoặc xoay vòng một khóa dùng chung trước khi xác định consumer vì có thể gây gián đoạn không dự kiến. Tuy nhiên, credential có dấu hiệu bị lộ cần được xử lý như sự cố: cô lập, thu hồi và khôi phục theo quy trình ứng phó.

## 11. Checklist review danh tính đặc quyền

- [ ] Mỗi tài khoản người dùng đặc quyền gắn với một cá nhân cụ thể và được bảo vệ bằng MFA.
- [ ] Không chia sẻ mật khẩu hoặc khóa quản trị giữa các thành viên hay đội.
- [ ] Mỗi service account có owner, workload, mục đích và scope cụ thể.
- [ ] Workload identity được tách theo job/repository/environment khi ranh giới tin cậy yêu cầu.
- [ ] Runner identity không tự động có quyền deploy hoặc quyền cloud của workload.
- [ ] Development, staging và production dùng trust policy, role và secret riêng.
- [ ] Build, scan, publish/sign và deploy không dùng chung một credential quản trị.
- [ ] Trust policy kiểm tra issuer, audience và claim phù hợp; không cấp quyền chỉ dựa vào tổ chức hoặc repository quá rộng.
- [ ] Ưu tiên token ngắn hạn và federation; credential tĩnh có owner, scope, rotation và kế hoạch thay thế.
- [ ] Secret chỉ được cấp cho job cần dùng; không đưa vào artifact, cache hoặc log.
- [ ] Break-glass identity tách riêng, có cảnh báo, thời hạn và hậu kiểm.
- [ ] Identity cũ được thu hồi sau khi chuyển đổi và có log xác nhận không còn sử dụng.
- [ ] Inventory có lịch review và quy trình thu hồi khi owner hoặc workload thay đổi.
- [ ] Audit log cho biết initiator, workload principal, tài nguyên, hành động và môi trường.

Không dùng chung tài khoản đặc quyền là điều kiện để kiểm soát quyền và điều tra sự cố trong pipeline CI/CD. Khi mỗi người và mỗi workload có danh tính riêng, quyền được giới hạn theo đội, job và môi trường, tổ chức có thể thu hồi đúng credential, giảm phạm vi ảnh hưởng và xác định chính xác ai hoặc workload nào đã thực hiện hành động trên artifact và hệ thống đích.
