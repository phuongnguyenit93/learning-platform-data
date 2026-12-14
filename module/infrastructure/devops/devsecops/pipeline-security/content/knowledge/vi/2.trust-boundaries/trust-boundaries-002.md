# Luồng dữ liệu và luồng cấp quyền qua các giai đoạn

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bảo vệ pipeline CI/CD nghĩa là kiểm soát toàn bộ đường đi từ mã nguồn và định nghĩa workflow đến runner, dependency, secret, artifact phát hành và môi trường triển khai. Mỗi giai đoạn vừa nhận dữ liệu từ giai đoạn trước, vừa sử dụng một số quyền để xử lý dữ liệu đó. Vì vậy, cần theo dõi đồng thời **luồng dữ liệu** (thứ gì được đưa vào, tạo ra và chuyển tiếp) và **luồng cấp quyền** (ai hoặc thành phần nào được phép đọc, ghi, ký hay triển khai).

Ranh giới tin cậy xuất hiện tại mỗi lần dữ liệu hoặc quyền đi qua một thành phần có mức tin cậy khác nhau. Một commit đã được chấp nhận vào nhánh bảo vệ có thể là đầu vào hợp lệ cho quy trình phát hành, nhưng nội dung của một pull request từ fork vẫn là dữ liệu không đáng tin cậy. Một runner thực thi mã kiểm thử có thể đọc repository, nhưng điều đó không tự động có nghĩa runner được đọc secret sản xuất hoặc có quyền phát hành. Một artifact đã được tải lên registry cũng chưa mặc nhiên là artifact được phép triển khai. Pipeline an toàn phải chứng minh được nguồn gốc của đầu vào, giới hạn quyền ở từng bước và xác minh điều kiện trước khi chuyển sang ranh giới tiếp theo.

## 1. Phân biệt luồng dữ liệu và luồng cấp quyền

Hai luồng này liên quan chặt chẽ nhưng trả lời hai câu hỏi khác nhau:

- **Luồng dữ liệu:** Mã nguồn, tệp cấu hình, tham số, dependency, kết quả kiểm thử, log, SBOM, artifact và bằng chứng build đi từ đâu đến đâu? Dữ liệu có thể bị thay đổi, giả mạo, đầu độc hoặc tiết lộ ở điểm nào?
- **Luồng cấp quyền:** Tác nhân nào khởi chạy pipeline? Workflow nhận danh tính nào? Job được cấp token hoặc credential gì? Runner được truy cập mạng, filesystem và dịch vụ nào? Ai có thể ghi artifact hoặc triển khai vào môi trường?

Một pipeline có thể truyền dữ liệu đúng nhưng vẫn không an toàn nếu một job không đáng tin cậy có quyền đọc secret. Ngược lại, quyền có thể được giới hạn chặt nhưng dữ liệu đầu vào vẫn nguy hiểm nếu dependency bị thay thế hoặc artifact không được kiểm chứng. Việc thiết kế cần xem xét cả hai luồng tại cùng một ranh giới.

| Giai đoạn | Dữ liệu đi qua | Quyền thường được sử dụng | Câu hỏi kiểm soát |
|---|---|---|---|
| Sự kiện và mã nguồn | Commit, pull request, tag, cấu hình workflow | Quyền đọc repository; quyền khởi chạy workflow | Ai tạo sự kiện và mã nào được phép kích hoạt job có đặc quyền? |
| Đánh giá workflow | YAML/workflow, biểu thức, tham số, đầu ra giữa job | Token điều khiển pipeline và quyền khai báo trong workflow | Ai được sửa workflow và dữ liệu đầu vào có thể điều khiển lệnh hay biểu thức không? |
| Runner | Source checkout, script, cache, log và file tạm | Quyền thực thi, filesystem, mạng, token của job | Mã đang chạy có thể tác động đến job hoặc runner khác không? |
| Dependency | Lockfile, package, action/plugin, image nền | Quyền tải và đọc registry; đôi khi quyền ghi cache | Dependency có được cố định phiên bản và xác minh nguồn không? |
| Secret và danh tính | Tham chiếu secret, token ngắn hạn, claim danh tính | Quyền đọc secret hoặc đổi danh tính lấy credential | Job nào thực sự cần credential, trong thời gian bao lâu và cho tài nguyên nào? |
| Build và kiểm thử | Binary, image, kết quả test, SBOM, log | Quyền tạo file và ghi kết quả | Đầu ra có gắn với đúng commit, workflow và dependency đã kiểm tra không? |
| Lưu trữ và ký artifact | Artifact, digest, chữ ký, attestation | Quyền ghi/đọc registry và quyền ký | Ai có thể thay artifact hoặc tạo bằng chứng nguồn gốc? |
| Triển khai | Artifact được chọn, cấu hình môi trường, trạng thái triển khai | Quyền phê duyệt và quyền triển khai | Có xác minh đúng digest, nguồn gốc và phê duyệt trước khi triển khai không? |

## 2. Mô hình luồng xuyên suốt

Luồng dữ liệu thường bắt đầu từ một sự kiện repository, đi qua bước kiểm tra và build, rồi tạo artifact bất biến để chuyển đến môi trường triển khai. Luồng quyền bắt đầu từ danh tính của tác nhân hoặc hệ thống kích hoạt, được workflow chuyển thành quyền của từng job, sau đó có thể đổi sang danh tính dịch vụ có phạm vi hẹp khi cần truy cập registry hoặc môi trường đích.

```mermaid
flowchart LR
    A[Commit / Pull request / Tag] --> B[Đánh giá workflow]
    B --> C[Runner cô lập]
    C --> D[Dependency đã khóa]
    D --> E[Build và kiểm thử]
    E --> F[Artifact và SBOM]
    F --> G[Registry bất biến]
    G --> H[Kiểm chứng nguồn gốc]
    H --> I[Phê duyệt môi trường]
    I --> J[Triển khai]
    K[Danh tính tác nhân] -.-> B
    L[Quyền tối thiểu theo job] -.-> C
    M[Danh tính phát hành ngắn hạn] -.-> G
    N[Danh tính triển khai riêng] -.-> J
```

Các mũi tên liền thể hiện đường đi chính của dữ liệu và artifact. Các mũi tên nét đứt biểu thị quyền hoặc danh tính được cấp cho một giai đoạn. Không nên dùng một token có quyền rộng xuyên suốt tất cả các bước: khi pipeline chuyển giai đoạn, quyền cần được đánh giá lại theo nhiệm vụ mới.

Ví dụ, job kiểm thử chỉ cần đọc mã và chạy test. Job phát hành cần thêm quyền ghi vào registry, nhưng chỉ sau khi các kiểm tra bắt buộc thành công. Job triển khai cần đọc artifact đã phát hành và có quyền tác động lên một môi trường cụ thể. Tách các quyền này giúp một script kiểm thử bị kiểm soát cũng không thể tự phát hành hoặc triển khai phiên bản tùy ý.

## 3. Ranh giới tại nguồn mã và định nghĩa workflow

Nguồn mã và workflow là điểm khởi đầu của chuỗi tin cậy. Pipeline cần phân biệt ít nhất các loại sự kiện sau:

- Pull request từ nhánh nội bộ đã được kiểm soát.
- Pull request từ fork hoặc nguồn bên ngoài.
- Commit đã hợp nhất vào nhánh được bảo vệ.
- Tag hoặc release được tạo theo quy trình phát hành.
- Workflow được gọi bởi workflow khác hoặc bởi một tác nhân tự động.

Các sự kiện này không có cùng mức tin cậy. Nội dung pull request có thể sửa script build, test, file cấu hình hoặc chính workflow. Nếu một workflow chạy mã do bên ngoài đóng góp mà đồng thời được đọc secret hoặc nhận token có quyền ghi, người đóng góp có thể khiến job sử dụng quyền đó theo cách ngoài dự kiến.

Các biện pháp kiểm soát chính gồm:

1. Bảo vệ nhánh phát hành bằng review bắt buộc, kiểm tra trạng thái và quy tắc đối với người có quyền hợp nhất.
2. Kiểm soát thay đổi đối với workflow, script build và cấu hình triển khai; yêu cầu người có trách nhiệm xem xét các thay đổi nhạy cảm.
3. Phân loại sự kiện và tách job dành cho mã không đáng tin cậy khỏi job có secret hoặc quyền ghi.
4. Cấp token repository ở phạm vi tối thiểu, chẳng hạn chỉ đọc nội dung khi job chỉ cần checkout và kiểm thử.
5. Kiểm tra dữ liệu từ sự kiện trước khi đưa vào lệnh shell, biểu thức workflow, tên nhánh, đường dẫn hoặc truy vấn.

Không nên nối trực tiếp giá trị do người dùng hoặc pull request cung cấp vào câu lệnh shell. Hãy truyền dữ liệu qua biến môi trường hoặc input đã được kiểm tra, dùng cách gọi lệnh có phân tách đối số và xác thực định dạng cho những giá trị được phép. Việc escape một chuỗi không thay thế được kiểm tra ngữ nghĩa: một giá trị có thể không phá cú pháp shell nhưng vẫn trỏ đến tài nguyên sai hoặc làm thay đổi lựa chọn phát hành.

Các action, plugin hoặc workflow dùng lại từ bên ngoài cũng là đầu vào của chuỗi tin cậy. Cố định chúng theo commit bất biến hoặc phiên bản đã được kiểm duyệt, xem xét quyền mà chúng yêu cầu và cập nhật theo quy trình có kiểm soát. Một tên phiên bản có thể thay đổi theo thời gian; tham chiếu commit đầy đủ giúp xác định chính xác mã đã được thực thi.

## 4. Ranh giới tại runner và môi trường thực thi

Runner biến dữ liệu đầu vào thành hoạt động thực thi. Từ thời điểm mã nguồn, script và dependency được chạy, chúng có thể đọc file, sử dụng biến môi trường, mở kết nối mạng và tác động đến các tiến trình khác trong phạm vi runner. Vì thế runner là một ranh giới đặc biệt quan trọng.

Nên ưu tiên runner tạm thời, được tạo cho một job hoặc một nhóm job cùng mức tin cậy rồi hủy sau khi hoàn tất. Nếu phải dùng runner dài hạn, cần giới hạn người có thể gửi job đến runner, cô lập tài khoản thực thi, cập nhật hệ điều hành và công cụ, xóa workspace/cache phù hợp sau mỗi lần chạy, đồng thời giám sát thay đổi bất thường. Runner dành cho pull request bên ngoài không nên dùng chung môi trường có credential hoặc dữ liệu nhạy cảm với job phát hành.

Kiểm soát cần xem xét cả bốn mặt:

- **Danh tính:** job chạy dưới tài khoản nào, token nào được gắn vào tiến trình và token có thể được tiến trình con kế thừa hay không.
- **Filesystem:** workspace, thư mục tạm, socket, thông tin xác thực của công cụ và cache nào có thể đọc hoặc ghi.
- **Mạng:** runner có thể kết nối đến registry, metadata service, API nội bộ hoặc endpoint triển khai nào.
- **Tính liên tục:** dữ liệu còn lại sau job có thể được job tiếp theo sử dụng hoặc đọc hay không.

Cache là một kênh truyền dữ liệu qua nhiều lần chạy. Nếu job không đáng tin cậy có thể ghi cache mà job phát hành tin cậy sẽ đọc, nội dung cache có thể trở thành đầu vào bị đầu độc. Phân vùng cache theo repository, nhánh hoặc mức tin cậy; tránh chia sẻ cache ghi được giữa job từ fork và job phát hành. Với dữ liệu nhạy cảm hoặc đầu ra cần độ tin cậy cao, hãy xác minh checksum hoặc tái tạo từ đầu vào đã khóa thay vì tin cache chỉ vì tên khóa giống nhau.

Runner cũng nên có quyền mạng phù hợp với nhiệm vụ. Job kiểm thử thường không cần truy cập mạng quản trị hoặc endpoint production. Nếu cần tải dependency, cho phép kết nối đến registry đã phê duyệt hoặc dùng proxy có kiểm soát. Hạn chế egress làm giảm khả năng mã bị xâm nhập gửi dữ liệu ra ngoài hoặc tải thêm công cụ trong lúc build.

## 5. Ranh giới tại dependency và chuỗi cung ứng phần mềm

Dependency bao gồm thư viện, package, image nền, compiler, action/plugin và công cụ build. Chúng thường được tải hoặc thực thi trong pipeline, vì vậy một dependency bị thay thế có thể làm sai lệch kết quả build dù mã ứng dụng không đổi.

Để giữ được khả năng tái lập và kiểm tra nguồn gốc:

- Duy trì lockfile và cố định phiên bản dependency trực tiếp lẫn gián tiếp khi hệ sinh thái hỗ trợ.
- Xác minh checksum hoặc chữ ký của gói tải về; ưu tiên registry nội bộ hoặc nguồn đã được phê duyệt.
- Quét lỗ hổng và chính sách giấy phép theo mức độ rủi ro, đồng thời xác định cách xử lý ngoại lệ có thời hạn.
- Tạo SBOM để ghi nhận thành phần đã đưa vào artifact; liên kết SBOM với digest của artifact tương ứng.
- Cố định image nền và công cụ build theo tham chiếu bất biến khi có thể.
- Theo dõi thay đổi dependency bằng review và cập nhật có kiểm soát, tránh tự động nâng phiên bản không giới hạn trong job phát hành.

Một kết quả quét không có lỗ hổng đã biết chỉ phản ánh dữ liệu và thời điểm quét. Nó không chứng minh dependency đến từ nguồn tin cậy hoặc không bị sửa đổi. Do đó, kiểm tra lỗ hổng cần kết hợp với xác minh nguồn, tính toàn vẹn và chính sách cho phép sử dụng.

## 6. Ranh giới tại secret và danh tính dịch vụ

Secret có thể là khóa API, mật khẩu registry, chứng thư, token cloud hoặc thông tin đăng nhập môi trường. Khi secret được đưa vào một job, mọi mã có thể đọc biến môi trường, file hoặc tiến trình liên quan đều có khả năng làm lộ secret. Việc che giá trị trong log chỉ giảm nguy cơ hiển thị trực tiếp; nó không ngăn mã độc gửi secret qua mạng, mã hóa giá trị trước khi in hoặc ghi vào artifact.

Thiết kế quyền truy cập secret theo nguyên tắc:

1. Chỉ job cần secret mới được phép yêu cầu secret đó.
2. Secret chỉ được cấp trong ngữ cảnh đã bảo vệ, chẳng hạn nhánh tin cậy hoặc môi trường có phê duyệt.
3. Credential có thời hạn ngắn, đối tượng sử dụng và phạm vi tài nguyên rõ ràng.
4. Không truyền secret qua output giữa job, tham số dòng lệnh, artifact, cache hoặc log.
5. Thu hồi hoặc xoay vòng credential khi có nghi ngờ lộ lọt; ghi nhận việc truy cập và sử dụng.

Khi nền tảng hỗ trợ, ưu tiên danh tính workload ngắn hạn thông qua cơ chế liên kết danh tính như OIDC thay cho khóa cloud tĩnh lưu lâu dài trong hệ thống CI. Nhà cung cấp dịch vụ cần xác minh các claim như repository, nhánh hoặc tag, workflow, môi trường và audience trước khi cấp credential. Chỉ bật quyền lấy token danh tính cho job thực sự cần nó. Một job có quyền yêu cầu token vẫn phải bị giới hạn ở đúng vai trò và tài nguyên đích.

Ví dụ về phân tách quyền theo job dưới đây mang tính minh họa cho workflow có hỗ trợ khai báo quyền theo job; cú pháp và tên quyền cần điều chỉnh theo nền tảng CI/CD đang sử dụng:

```yaml
jobs:
  verify:
    permissions:
      repository-content: read
    steps:
      - name: Checkout source
        run: checkout-source
      - name: Run tests
        run: run-tests

  publish:
    needs: verify
    if: trusted_release_event
    permissions:
      repository-content: read
      workload-identity: request
    steps:
      - name: Obtain short-lived registry identity
        run: exchange-workload-identity
      - name: Publish verified artifact
        run: publish-artifact
```

Tên quyền trong ví dụ là nhãn khái niệm, không phải schema có thể sao chép trực tiếp cho một nhà cung cấp cụ thể. Ý nghĩa cần giữ là job kiểm thử chỉ đọc nguồn; job phát hành chỉ được chạy trong sự kiện phát hành đáng tin cậy và có thêm quyền danh tính đúng lúc cần ghi registry. Nếu job phát hành không cần sửa repository, không cấp quyền ghi repository cho nó.

## 7. Ranh giới tại build, artifact và bằng chứng nguồn gốc

Build chuyển mã nguồn và dependency thành đầu ra có thể triển khai. Đầu ra có thể là gói nhị phân, container image, bundle frontend, chart, manifest hoặc gói cài đặt. Cần gắn đầu ra với danh tính của lần build đã tạo ra nó.

Ít nhất, hệ thống nên ghi nhận và có thể truy xuất:

- Commit hoặc revision nguồn chính xác.
- Phiên bản workflow và định nghĩa build đã chạy.
- Danh tính job/runner hoặc môi trường build.
- Dependency và công cụ quan trọng, có thể tham chiếu đến lockfile và SBOM.
- Kết quả kiểm tra bắt buộc và các ngoại lệ đã được phê duyệt.
- Digest của artifact được tạo ra.
- Danh tính đã ghi artifact và bằng chứng ký/attestation nếu có.

Digest giúp định danh nội dung artifact. Nếu hai môi trường nhận cùng một digest, chúng đang tham chiếu đến cùng nội dung theo thuật toán băm được sử dụng. Tuy nhiên, digest tự nó không chứng minh ai tạo artifact hoặc artifact có an toàn hay không. Bằng chứng nguồn gốc (provenance/attestation) cần liên kết digest với nguồn, workflow, lần build và danh tính tạo ra nó; chữ ký giúp phát hiện bằng chứng bị thay đổi và xác định bên ký.

Registry nên hỗ trợ quyền ghi và đọc tách biệt, lưu artifact theo cách bất biến hoặc có kiểm soát phiên bản, đồng thời ghi log thao tác. Job build có thể được cấp quyền ghi vào vùng lưu trữ dành cho artifact của chính lần build đó. Quyền xóa, ghi đè tag phát hành hoặc thay đổi cấu hình registry nên thuộc vai trò quản trị được kiểm soát riêng.

Không nên build lại riêng cho từng môi trường nếu mục tiêu là triển khai cùng một bản đã được kiểm chứng. Thay vào đó, build một lần, xác minh và lưu artifact theo digest, rồi promote chính digest đó qua staging và production. Nếu cấu hình môi trường được đóng gói riêng, cần ghi nhận rõ phần cấu hình nào thay đổi và bảo vệ nó bằng quy trình tương ứng.

## 8. Ranh giới tại security gate và triển khai

Security gate là điều kiện để dữ liệu hoặc quyền được phép đi tiếp. Gate có thể kiểm tra test, chất lượng mã, secret scanning, dependency scanning, container scanning, SBOM, chữ ký, provenance, chính sách artifact và phê duyệt môi trường. Một gate hữu ích phải có tiêu chí xác định, kết quả có thể kiểm toán và cách xử lý ngoại lệ rõ ràng.

Trước khi triển khai, hệ thống nên xác minh tối thiểu:

1. Artifact được chọn có đúng digest đã được pipeline tin cậy tạo ra không?
2. Bằng chứng nguồn gốc có chữ ký hợp lệ và chỉ ra đúng repository, revision, workflow cùng lần build được phép không?
3. Các security gate bắt buộc đã đạt và ngoại lệ còn hiệu lực không?
4. Artifact có thuộc phạm vi phát hành của môi trường đích không?
5. Người hoặc quy trình phê duyệt có quyền đối với môi trường đó không?

Quyền triển khai nên được cấp cho job hoặc dịch vụ chuyên trách, theo từng môi trường và trong thời gian cần thiết. Job kiểm thử, job tạo tài liệu hoặc job chạy từ pull request không nên kế thừa quyền production. Với môi trường nhạy cảm, yêu cầu phê duyệt độc lập và giới hạn người có thể phê duyệt hoặc thay đổi quy tắc bảo vệ. Tài khoản triển khai chỉ nên có quyền cập nhật đúng ứng dụng, namespace, project hoặc nhóm tài nguyên cần thiết.

Một quy trình gate có thể được biểu diễn như sau:

```mermaid
flowchart TD
    A[Artifact theo digest] --> B{Provenance hợp lệ?}
    B -- Không --> X[Từ chối và ghi nhận]
    B -- Có --> C{Security gate đạt?}
    C -- Không --> X
    C -- Có --> D{Môi trường đã được phê duyệt?}
    D -- Không --> W[Chờ phê duyệt]
    W --> D
    D -- Có --> E[Nhận danh tính triển khai giới hạn]
    E --> F[Triển khai đúng digest]
    F --> G[Kiểm tra sau triển khai và ghi audit]
```

Gate cần fail closed đối với điều kiện bắt buộc: nếu không xác minh được digest, chữ ký hoặc quyền phê duyệt, pipeline không được tự coi đó là thành công. Ngoại lệ khẩn cấp cần có người chịu trách nhiệm, lý do, phạm vi, thời hạn và dấu vết để rà soát sau đó. Không nên dùng một biến tùy ý trong workflow để bỏ qua mọi gate mà không có kiểm soát độc lập.

## 9. Kiểm toán và khả năng truy vết

Log pipeline cần cho phép trả lời được ai đã khởi chạy một lần build, mã nào được sử dụng, workflow nào thực thi, dependency nào được nạp, job nào nhận quyền gì, artifact nào được tạo và ai đã triển khai artifact đó. Để làm được điều này, cần liên kết các bản ghi bằng mã lần chạy, commit, digest và danh tính dịch vụ.

Thông tin kiểm toán nên gồm sự kiện kích hoạt, người hoặc danh tính tự động khởi chạy, thay đổi workflow được phê duyệt, quyền token theo job, lần truy cập secret ở mức metadata, kết quả gate, digest artifact, bằng chứng ký, quyết định phê duyệt và kết quả triển khai. Log phải được bảo vệ khỏi sửa/xóa bởi chính job mà nó ghi nhận; với hệ thống quan trọng, chuyển log đến nơi lưu trữ tập trung có quyền truy cập tách biệt.

Không ghi giá trị secret vào log hoặc đưa chúng vào dữ liệu kiểm toán. Chỉ ghi metadata cần thiết như tên tham chiếu secret, danh tính truy cập, thời điểm và kết quả. Đồng bộ thời gian, giữ lại log theo yêu cầu vận hành và bảo mật, đồng thời hạn chế người có thể đọc log vì chúng vẫn có thể chứa mã nguồn, đường dẫn nội bộ hoặc dữ liệu nhạy cảm.

## 10. Tình huống minh họa: pull request và phát hành production

Giả sử một nhóm phát triển nhận pull request từ fork, sau đó hợp nhất thay đổi vào nhánh chính và tạo bản phát hành.

**Khi pull request được mở:** workflow chạy kiểm tra cú pháp, unit test và phân tích mã trong runner tạm thời. Job chỉ nhận quyền đọc cần thiết. Nó không được đọc secret phát hành, không có quyền ghi registry phát hành và không có quyền triển khai. Cache được tách khỏi luồng phát hành. Mọi giá trị từ pull request được kiểm tra trước khi đưa vào lệnh hoặc biểu thức.

**Sau khi thay đổi được review và hợp nhất:** workflow tin cậy chạy lại các bước cần thiết trên revision đã hợp nhất. Dependency được lấy từ lockfile và nguồn được phê duyệt. Build tạo artifact, SBOM và bằng chứng nguồn gốc liên kết với commit cùng định nghĩa workflow. Job phát hành dùng danh tính workload ngắn hạn để ghi artifact vào registry. Quyền ký hoặc phát hành được giới hạn theo repository và sự kiện phát hành hợp lệ.

**Khi triển khai production:** hệ thống lấy artifact theo digest đã được phát hành. Bộ kiểm tra xác minh chữ ký, provenance, kết quả gate và chính sách môi trường. Sau phê duyệt, job triển khai nhận danh tính riêng có quyền cập nhật đúng tài nguyên production. Kết quả triển khai và digest thực tế được ghi vào audit log.

Nếu một dependency bị phát hiện có vấn đề sau phát hành, nhóm có thể truy từ digest về SBOM, lần build, commit, workflow và danh tính đã ghi artifact. Khả năng truy vết này giúp xác định những bản phát hành bị ảnh hưởng và lựa chọn biện pháp xử lý dựa trên bằng chứng.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng cùng một token quyền rộng cho mọi job | Job kiểm thử có thể ghi mã, phát hành hoặc triển khai | Cấp quyền theo job, chỉ mở rộng tại bước cần thiết |
| Pull request bên ngoài được truy cập secret | Mã không đáng tin cậy có thể làm lộ credential | Tách workflow/job không có secret và dùng runner cô lập |
| Runner dùng lại workspace hoặc cache giữa các mức tin cậy | Mã độc hoặc dữ liệu cũ có thể tồn tại sang lần chạy sau | Dùng runner tạm thời, phân vùng cache và dọn dữ liệu |
| Dependency được tải theo tag có thể thay đổi | Cùng workflow có thể nhận mã khác ở các lần chạy | Khóa phiên bản, xác minh checksum/chữ ký và quản lý nguồn |
| Chỉ tin tag artifact hoặc tên image | Tag có thể bị ghi đè để trỏ đến nội dung khác | Triển khai theo digest và xác minh provenance |
| Build lại artifact khi promote sang production | Artifact production có thể khác artifact đã kiểm thử | Promote cùng digest qua các môi trường |
| Chỉ dựa vào che secret trong log | Mã độc vẫn có thể gửi secret ra ngoài | Giảm quyền truy cập, dùng credential ngắn hạn và kiểm soát mạng |
| Cho phép bỏ qua gate bằng biến workflow tùy ý | Điều kiện bảo vệ có thể bị vô hiệu hóa | Quản lý ngoại lệ độc lập, có người chịu trách nhiệm và audit |

## 12. Checklist rà soát luồng dữ liệu và quyền

Khi đánh giá một pipeline, hãy đi theo đường đi từ nguồn đến triển khai và trả lời các câu hỏi sau:

- [ ] Đã phân loại sự kiện kích hoạt theo mức tin cậy và tách luồng pull request bên ngoài chưa?
- [ ] Thay đổi workflow, script build và cấu hình triển khai có được review phù hợp không?
- [ ] Mỗi job chỉ nhận quyền đọc/ghi và token cần thiết cho nhiệm vụ của nó chưa?
- [ ] Runner có được cô lập, làm sạch và giới hạn truy cập mạng không?
- [ ] Cache có bị chia sẻ giữa job không đáng tin cậy và job phát hành không?
- [ ] Dependency, action, plugin, image nền và công cụ build có được cố định và xác minh nguồn không?
- [ ] Secret chỉ xuất hiện trong job và môi trường được phép, với thời hạn và phạm vi hẹp không?
- [ ] Artifact có digest, SBOM và bằng chứng nguồn gốc gắn với đúng revision và lần build không?
- [ ] Registry có tách quyền ghi, đọc, xóa và có audit cho thay đổi artifact không?
- [ ] Security gate có tiêu chí rõ ràng, xử lý ngoại lệ có kiểm soát và fail closed không?
- [ ] Triển khai có xác minh digest/provenance, yêu cầu phê duyệt phù hợp và dùng danh tính riêng không?
- [ ] Log có đủ thông tin truy vết mà không làm lộ secret hoặc dữ liệu nhạy cảm không?

Một ranh giới tin cậy chỉ có ý nghĩa khi cả dữ liệu đi qua và quyền được cấp qua ranh giới đó đều được kiểm soát. Khi mỗi giai đoạn có đầu vào xác định, danh tính riêng, quyền tối thiểu, đầu ra có thể xác minh và dấu vết kiểm toán, pipeline có thể chứng minh vì sao một artifact được phép đi từ mã nguồn đến môi trường triển khai.
