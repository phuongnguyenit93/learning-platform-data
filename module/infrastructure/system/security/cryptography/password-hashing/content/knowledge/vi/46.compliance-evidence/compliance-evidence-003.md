# Evidence cấu hình password hashing

Evidence cấu hình là tập hợp bằng chứng có thể kiểm tra được, cho thấy hệ thống đang lưu và xác minh mật khẩu theo chính sách bảo mật đã phê duyệt. Với password hashing, bằng chứng cần trả lời được những câu hỏi như: thuật toán nào đang được sử dụng, tham số chi phí được cấu hình ra sao, salt được tạo và lưu thế nào, pepper được quản lý ở đâu, thư viện nào thực thi việc băm, và hệ thống có nâng cấp hash cũ khi người dùng đăng nhập hay không.

Một tệp cấu hình hoặc ảnh chụp màn hình riêng lẻ thường chưa đủ. Cấu hình trong repository có thể khác cấu hình đang chạy; một pipeline có thể triển khai sai môi trường; một thư viện có thể âm thầm dùng mặc định khác với dự định. Vì vậy, evidence cần liên kết **yêu cầu**, **cấu hình mong muốn**, **cấu hình thực tế**, **kết quả kiểm thử** và **dấu vết thay đổi** thành một chuỗi có thể truy nguyên.

## 1. Mục tiêu và phạm vi evidence

Evidence cấu hình phục vụ ba mục tiêu chính:

- **Chứng minh thiết kế:** chính sách password hashing đã xác định thuật toán, cách tạo salt, tham số chi phí, cách dùng pepper nếu có và cách xác minh mật khẩu.
- **Chứng minh triển khai:** ứng dụng đang chạy đúng cấu hình được phê duyệt, dùng thư viện phù hợp và không có đường xác thực bỏ qua cơ chế bảo vệ.
- **Chứng minh vận hành:** có kiểm thử, theo dõi, quản lý thay đổi và quy trình nâng cấp khi chính sách hoặc thư viện thay đổi.

Trước khi thu thập, xác định rõ hệ thống, môi trường, dịch vụ, khoảng thời gian, phiên bản phần mềm và phạm vi tài khoản liên quan. Ví dụ: “dịch vụ authentication production, phiên bản triển khai 2026.11.4, cấu hình KDF có hiệu lực tại thời điểm 2026-11-29 09:00 UTC”. Một bằng chứng không có phạm vi và thời điểm sẽ khó chứng minh nó áp dụng cho hệ thống nào.

Evidence có thể dùng cho kiểm toán nội bộ, đánh giá nhà cung cấp, rà soát kiểm soát hoặc điều tra sự cố. Việc có đủ evidence kỹ thuật không tự động chứng minh tổ chức tuân thủ mọi yêu cầu pháp lý hay tiêu chuẩn. Người phụ trách cần ánh xạ bằng chứng tới yêu cầu cụ thể, xác định phạm vi đánh giá và ghi nhận ngoại lệ.

## 2. Những nội dung cấu hình cần chứng minh

### Thuật toán và tham số KDF

Ghi lại thuật toán đang dùng cho mật khẩu mới và thuật toán còn tồn tại trong dữ liệu cũ. Với mỗi thuật toán, cần có tham số thực tế mà ứng dụng truyền vào thư viện, không chỉ ghi tên thuật toán trong tài liệu thiết kế.

| Nội dung | Evidence cần có | Điều cần xác minh |
|---|---|---|
| Thuật toán | Tên KDF, định dạng hash được lưu và chính sách chọn thuật toán | Thuật toán đang chạy khớp chính sách được phê duyệt |
| Phiên bản thư viện | Tên package, phiên bản, nguồn phát hành và lockfile/SBOM | Bản đang triển khai không bị thay thế bởi phiên bản ngoài dự kiến |
| Tham số chi phí | Memory cost, time cost/iterations, parallelism hoặc work factor tương ứng | Giá trị thực tế được truyền vào hàm tạo hash và verify |
| Định dạng lưu | Phiên bản định dạng hoặc chuỗi hash có metadata cần thiết | Có thể xác minh và nhận biết hash cũ cần nâng cấp |
| Benchmark | Kết quả đo trên phần cứng hoặc runtime đại diện | Tham số đáp ứng mục tiêu chống đoán và giới hạn năng lực phục vụ |

Ví dụ, nếu dùng Argon2id, evidence nên ghi phiên bản Argon2, memory cost, time cost, parallelism và độ dài đầu ra. Nếu dùng bcrypt, cần ghi work factor và giới hạn độ dài đầu vào mà thư viện áp dụng. Với scrypt, ghi các tham số chi phí bộ nhớ và CPU; với PBKDF2, ghi PRF, số vòng lặp và độ dài đầu ra. Không sao chép tham số mẫu từ tài liệu vào hồ sơ như thể đó là cấu hình production: phải lấy giá trị thực tế từ ứng dụng đang chạy.

### Salt

Evidence cần chứng minh mỗi mật khẩu được băm với salt ngẫu nhiên riêng, được tạo bằng bộ sinh số ngẫu nhiên mật mã và được lưu cùng metadata hash theo định dạng mà thư viện hỗ trợ. Salt không cần giữ bí mật như pepper, nhưng giá trị salt gắn với bản ghi người dùng vẫn có thể là dữ liệu nhạy cảm. Hồ sơ kiểm toán nên dùng cấu hình và kết quả kiểm thử tổng hợp, không xuất danh sách salt hoặc bản ghi hash của người dùng thật.

Các bằng chứng hữu ích gồm:

- Mã nguồn hoặc tài liệu triển khai chỉ ra nơi gọi hàm sinh salt/hash của thư viện.
- Cấu hình độ dài salt hoặc hành vi mặc định đã được xác nhận của phiên bản thư viện.
- Kiểm thử chứng minh hai lần tạo hash cho cùng mật khẩu tạo ra kết quả khác nhau do salt khác nhau.
- Kiểm thử verify xác nhận thư viện đọc được salt và tham số từ định dạng hash đã lưu.

Không tự viết thuật toán tạo salt bằng timestamp, UUID thông thường hoặc PRNG không mật mã. Nếu thư viện tự sinh salt, evidence phải xác định đúng API và phiên bản thư viện đang thực thi.

### Pepper và quản lý khóa

Nếu hệ thống dùng pepper, bằng chứng cần cho thấy pepper được giữ tách khỏi cơ sở dữ liệu hash, chẳng hạn trong secret manager, KMS hoặc HSM; quyền truy cập theo nguyên tắc tối thiểu; có audit log; và có quy trình xoay vòng, phiên bản hóa, phục hồi khi sự cố.

Trong evidence bundle, chỉ ghi thông tin tham chiếu đã được phân loại là an toàn để chia sẻ, ví dụ loại dịch vụ quản lý khóa, tên môi trường, mã phiên bản không bí mật hoặc kết quả kiểm tra quyền. Không xuất giá trị pepper, key material, secret, token truy cập hay bản sao cấu hình có chứa bí mật. Nếu cần chứng minh khóa tồn tại và ứng dụng truy cập được, dùng báo cáo trạng thái đã che dữ liệu và log audit đã lọc.

### Xác minh và nâng cấp hash

Evidence cần bao phủ cả đường tạo hash và đường xác minh:

- Đăng ký hoặc đổi mật khẩu gọi đúng hàm tạo hash với cấu hình hiện hành.
- Đăng nhập dùng hàm verify của thư viện, không so sánh hash tự xây dựng hoặc dùng phép mã hóa có thể đảo ngược.
- Đầu vào sai định dạng, lỗi kho dữ liệu hoặc lỗi KDF được xử lý an toàn và không làm lộ thông tin xác thực.
- Cơ chế `needs_rehash` nhận diện hash dùng thuật toán hoặc tham số cũ.
- Sau lần đăng nhập thành công, hash cũ được nâng cấp theo chính sách và cập nhật an toàn vào kho dữ liệu.
- Nếu dùng pepper có phiên bản, quy trình nâng cấp có thể xử lý bản ghi gắn với phiên bản pepper cũ theo kế hoạch đã phê duyệt.

Không đưa mật khẩu, hash thật hoặc token phiên vào ảnh chụp, log hay tệp evidence để chứng minh các bước trên. Dùng tài khoản thử nghiệm riêng, dữ liệu giả và kết quả test đã làm sạch.

## 3. Xây dựng ma trận yêu cầu và bằng chứng

Một ma trận giúp người rà soát đi từ yêu cầu đến bằng chứng cụ thể và biết bằng chứng nào còn thiếu.

| Yêu cầu/kiểm soát nội bộ | Bằng chứng đề xuất | Cách xác minh |
|---|---|---|
| Mật khẩu được lưu bằng password KDF phù hợp | Tài liệu kiến trúc, mã nguồn gọi KDF, cấu hình runtime | Đối chiếu thuật toán trong code với giá trị thực tế ở production |
| Tham số KDF được phê duyệt | Chính sách tham số, cấu hình đã triển khai, kết quả benchmark | So sánh giá trị, phiên bản và môi trường; kiểm tra thời điểm phê duyệt |
| Salt riêng cho từng mật khẩu | Mã nguồn/API thư viện, unit test với dữ liệu giả | Tạo hash nhiều lần và xác minh salt không bị tái sử dụng |
| Pepper được bảo vệ nếu sử dụng | Cấu hình tham chiếu KMS/HSM, IAM policy đã che, audit log | Kiểm tra quyền truy cập và xác nhận không có secret trong database hoặc evidence |
| Hash cũ được nâng cấp | Mã nguồn `needs_rehash`, test migration, metric tổng hợp | Kiểm tra hash cũ được nhận diện và nâng cấp sau verify thành công |
| Luồng đăng nhập được bảo vệ | Cấu hình rate limit, test xác thực, log sự kiện đã làm sạch | Xác nhận request bị chặn không chạy KDF không cần thiết và lỗi không tiết lộ tài khoản |
| Thay đổi cấu hình được kiểm soát | Pull request, phê duyệt, CI/CD run, deployment record | Đối chiếu commit, người duyệt, artifact và phiên bản đang chạy |
| Cấu hình được giám sát | Dashboard, alert rule, sự kiện cảnh báo thử nghiệm | Kích hoạt thử có kiểm soát và xác nhận cảnh báo tới đúng nơi |

Tên kiểm soát trong ma trận cần lấy từ chính sách hoặc khung đánh giá đang áp dụng cho tổ chức. Không tự gán mã điều khoản của một tiêu chuẩn khi chưa kiểm tra đúng phiên bản và phạm vi. Một evidence có thể hỗ trợ nhiều yêu cầu, nhưng phải ghi rõ lý do và giới hạn chứng minh của nó.

## 4. Thu thập cấu hình mong muốn và cấu hình thực tế

Evidence nên có ít nhất hai góc nhìn:

**Cấu hình mong muốn** cho biết tổ chức định triển khai điều gì. Nguồn thường là repository, file cấu hình được quản lý, Infrastructure as Code, biến cấu hình đã khai báo, chính sách bảo mật và pull request được duyệt.

**Cấu hình thực tế** cho biết tiến trình đang chạy điều gì. Nguồn có thể là endpoint quản trị chỉ đọc, báo cáo runtime đã làm sạch, lệnh chẩn đoán của ứng dụng, trạng thái package trong image đang chạy hoặc cấu hình được xuất từ hệ thống triển khai.

Không lấy file `.env`, secret store export hoặc dump bộ nhớ làm evidence mặc định vì chúng có thể chứa bí mật. Thay vào đó, ứng dụng nên cung cấp báo cáo cấu hình an toàn chỉ gồm tên thuật toán, tham số không bí mật, phiên bản thư viện, môi trường và phiên bản chính sách. Báo cáo này cần được tạo từ đúng tiến trình hoặc artifact đang chạy, có thời điểm và định danh instance để người kiểm tra xác định nguồn.

Ví dụ, repository khai báo Argon2id với memory cost 64 MiB nhưng runtime report cho thấy 32 MiB. Đây là chênh lệch cần điều tra: có thể biến môi trường ghi đè, image chưa được cập nhật hoặc code đang dùng mặc định khác. Không đánh dấu evidence đạt chỉ vì file cấu hình trong Git đúng.

### Quy trình thu thập đề xuất

1. Xác định control, hệ thống, môi trường, phiên bản và khoảng thời gian cần chứng minh.
2. Lấy chính sách và cấu hình mong muốn từ nguồn được quản lý, ghi commit hoặc version.
3. Lấy runtime report chỉ đọc từ ứng dụng hoặc nền tảng đang chạy; xác minh report không chứa secret.
4. Thu thập phiên bản thư viện, SBOM hoặc lockfile và deployment record tương ứng.
5. Lấy test report, benchmark, kết quả kiểm tra salt/verify/rehash và bằng chứng rate limit phù hợp.
6. Thu thập phê duyệt thay đổi, audit log KMS/HSM đã lọc và dashboard/alert liên quan nếu nằm trong phạm vi.
7. Đối chiếu các nguồn; ghi nhận sai lệch, ngoại lệ, người xử lý và thời hạn khắc phục.
8. Tạo manifest, tính checksum cho tệp evidence, lưu vào kho được kiểm soát và ghi lại người thu thập.

## 5. Cấu trúc evidence bundle

Một bundle nên có cấu trúc nhất quán để người khác có thể tìm, kiểm tra và cập nhật. Ví dụ:

```text
password-hashing-evidence/
  manifest.yml
  01-policy/
    password-hashing-policy.pdf
    parameter-approval.md
  02-configuration/
    desired-config-redacted.yml
    runtime-config-report.json
    library-inventory.txt
  03-implementation/
    source-references.md
    deployment-record.json
  04-validation/
    salt-and-verify-test-report.pdf
    rehash-test-report.pdf
    kdf-benchmark-summary.csv
  05-key-management/
    kms-access-review-redacted.pdf
    key-rotation-test-summary.md
  06-monitoring/
    dashboard-export.pdf
    alert-test-report.md
  checksums.sha256
```

Chỉ tạo các thư mục hoặc tệp phù hợp với phạm vi thực tế. Không tạo tệp trống để làm như đã có evidence. Các tệp chứa cấu hình hoặc log phải được rà soát và làm sạch trước khi đưa vào bundle.

Manifest có thể chứa các trường sau:

```yaml
evidence_bundle:
  id: PH-EVIDENCE-2026-11
  system: authentication-service
  environment: production
  collected_at: "2026-11-29T09:00:00Z"
  collector_role: security-engineering
  scope:
    service_version: "2026.11.4"
    policy_version: "password-policy-v3"
    period_start: "2026-11-01T00:00:00Z"
    period_end: "2026-11-29T09:00:00Z"
  evidence:
    - id: CFG-001
      path: 02-configuration/runtime-config-report.json
      source: authentication-runtime-report
      collected_at: "2026-11-29T09:00:00Z"
      classification: internal
      controls:
        - PASSWORD-KDF-CONFIG
    - id: TEST-004
      path: 04-validation/rehash-test-report.pdf
      source: ci-test-run
      collected_at: "2026-11-28T16:30:00Z"
      classification: internal
      controls:
        - PASSWORD-HASH-UPGRADE
```

Đây là cấu trúc minh họa. Thay mã hệ thống, thời gian, phiên bản và tên kiểm soát bằng giá trị thật; không dùng các giá trị mẫu như bằng chứng thực tế. Manifest cũng nên ghi người phê duyệt hoặc tham chiếu tới bản ghi phê duyệt nếu quy trình yêu cầu.

## 6. Bảo vệ tính toàn vẹn và nguồn gốc evidence

Evidence có giá trị khi người rà soát tin được rằng nội dung không bị sửa sau khi thu thập và biết nó đến từ đâu. Với mỗi tệp, ghi nguồn, người hoặc vai trò thu thập, thời gian UTC, phương pháp thu thập, phạm vi, phân loại dữ liệu và checksum.

Ví dụ trên PowerShell để tính SHA-256 cho một tệp đã thu thập:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\02-configuration\runtime-config-report.json
```

Trên hệ thống hỗ trợ `sha256sum`, có thể dùng:

```bash
sha256sum 02-configuration/runtime-config-report.json
```

Checksum giúp phát hiện thay đổi nội dung; nó không tự chứng minh nguồn gốc hoặc người tạo tệp. Để tăng độ tin cậy, lưu manifest và checksum trong kho có kiểm soát truy cập, bật versioning hoặc immutable retention theo chính sách, và ký manifest bằng cơ chế chữ ký được tổ chức quản lý nếu cần mức đảm bảo cao hơn.

Nếu evidence được chuyển giữa các nhóm, ghi lại người bàn giao, người tiếp nhận, thời điểm, mục đích và checksum khi nhận. Với dữ liệu phục vụ điều tra sự cố, duy trì chain of custody theo quy trình ứng phó và yêu cầu pháp lý liên quan. Không chỉnh sửa bản gốc; mọi thao tác che dữ liệu hoặc chuyển đổi định dạng nên tạo bản dẫn xuất, ghi rõ nguồn và phương pháp.

## 7. Bảo vệ dữ liệu nhạy cảm trong evidence

Evidence cấu hình không nên trở thành một bản sao mới của kho credential. Trước khi lưu hoặc chia sẻ, rà soát các trường có thể làm lộ bí mật:

| Dữ liệu | Cách xử lý |
|---|---|
| Mật khẩu rõ, OTP, recovery code | Không thu thập; xóa khỏi bản dẫn xuất và xử lý sự cố nếu xuất hiện ngoài ý muốn |
| Password hash thật và bản ghi người dùng | Không đưa vào bundle cấu hình; dùng dữ liệu thử nghiệm tổng hợp |
| Pepper, private key, secret, access token | Tuyệt đối không xuất giá trị; chỉ giữ báo cáo trạng thái/quyền đã làm sạch |
| Salt gắn với tài khoản thật | Không cần cho evidence cấu hình; dùng test fixture giả hoặc kết quả tổng hợp |
| Email, account ID, IP, session ID | Che hoặc tổng hợp nếu không cần cho mục đích kiểm tra |
| Tên máy, endpoint nội bộ, key identifier | Phân loại theo chính sách; chỉ chia sẻ khi người rà soát cần và được phép |
| Log xác thực | Lọc dữ liệu bí mật, giới hạn quyền, ghi thời hạn lưu và nguồn xuất |

Áp dụng nguyên tắc tối thiểu: chỉ thu thập phần dữ liệu cần để chứng minh yêu cầu. Nếu cần chứng minh KMS/HSM có audit, dùng bản trích xuất đã lọc chỉ thể hiện loại thao tác, kết quả, thời gian và principal đã được phân loại phù hợp. Không đính kèm toàn bộ log quản lý khóa nếu trong đó có metadata nhạy cảm ngoài phạm vi.

Phân loại evidence theo chính sách dữ liệu của tổ chức, ví dụ Internal, Confidential hoặc Restricted. Kho lưu trữ cần có kiểm soát truy cập theo vai trò, mã hóa khi truyền và khi lưu, audit truy cập, thời hạn lưu và quy trình hủy an toàn. Chỉ chia sẻ cho auditor hoặc bên thứ ba qua kênh được phê duyệt.

## 8. Đánh giá chất lượng và độ mới của evidence

Một bằng chứng có thể đúng tại thời điểm thu thập nhưng không còn phản ánh hệ thống sau một lần deploy. Vì vậy, evidence cần có ngày hết hiệu lực hoặc điều kiện phải thu thập lại.

Đánh giá từng mục theo các tiêu chí:

- **Liên quan:** bằng chứng có trực tiếp hỗ trợ yêu cầu được ánh xạ không?
- **Đầy đủ:** có đủ môi trường, phiên bản, thời gian và tham số cần thiết không?
- **Chính xác:** dữ liệu đến từ nguồn có thẩm quyền và được đối chiếu với runtime không?
- **Có thể tái kiểm tra:** người khác có thể lặp lại cách thu thập hoặc xác minh checksum không?
- **Còn hiệu lực:** bằng chứng có bao phủ thời kỳ đánh giá và chưa bị thay đổi bởi deploy/chính sách mới không?
- **An toàn:** bằng chứng đã được rà soát để không chứa secret hoặc dữ liệu cá nhân ngoài mục đích không?

Thu thập lại evidence khi thuật toán, tham số KDF, thư viện, cấu hình salt/pepper, môi trường triển khai, đường đăng nhập hoặc quy trình rehash thay đổi. Cũng cần rà soát định kỳ theo lịch kiểm soát nội bộ. Một bản benchmark cũ không chứng minh được năng lực hiện tại nếu phần cứng hoặc concurrency đã thay đổi.

Nếu cấu hình mong muốn và runtime không khớp, không xóa dấu vết hoặc sửa report để làm cho chúng giống nhau. Ghi nhận sai lệch, xác định ảnh hưởng, người chịu trách nhiệm, biện pháp tạm thời, kế hoạch khắc phục và evidence xác nhận sau khi sửa.

## 9. Ví dụ kiểm tra một hồ sơ cấu hình

Giả sử nhóm kiểm toán nhận được ba tệp: cấu hình KDF trong repository, runtime report từ production và kết quả kiểm thử rehash từ CI. Cách rà soát có thể thực hiện như sau:

1. Xác minh commit của cấu hình thuộc phiên bản được phê duyệt và liên kết tới deployment record.
2. Kiểm tra runtime report được lấy từ đúng service version, environment và thời điểm; xác nhận không có biến môi trường ghi đè ngoài dự kiến.
3. Đối chiếu tên thuật toán và toàn bộ tham số với chính sách được duyệt; kiểm tra giá trị thật thay vì chỉ xem tên biến cấu hình.
4. Kiểm tra lockfile/SBOM để xác định phiên bản thư viện đang được đóng gói.
5. Đọc test report để xác nhận test tạo hash, verify mật khẩu đúng/sai và nâng cấp hash cũ đều chạy thành công.
6. Kiểm tra benchmark có ghi phần cứng, runtime, tham số và phương pháp đo; xác định kết quả có đại diện cho production hay không.
7. Kiểm tra manifest, checksum, phân loại và quyền truy cập bundle; xác nhận không có password hash hoặc secret thật.

Nếu repository và runtime report khớp, test report còn hiệu lực và checksum xác minh đúng, hồ sơ có thể hỗ trợ kết luận rằng cấu hình được triển khai theo chính sách trong phạm vi đã kiểm tra. Kết luận vẫn cần giới hạn theo thời gian, môi trường và các kiểm soát thực sự đã được kiểm thử. Ba tệp đó chưa chứng minh toàn bộ tổ chức tuân thủ mọi yêu cầu.

## 10. Các lỗi thường gặp khi chuẩn bị evidence

- **Chỉ chụp màn hình cấu hình:** ảnh có thể thiếu nguồn, phiên bản, thời gian hoặc bị chỉnh sửa; hãy kèm dữ liệu xuất và thông tin truy nguyên.
- **Chỉ dùng cấu hình trong Git:** không chứng minh runtime đang dùng cùng giá trị; cần runtime report hoặc bằng chứng triển khai độc lập.
- **Ghi thuật toán nhưng bỏ tham số:** không thể đánh giá chi phí chống đoán nếu thiếu work factor, memory cost, iterations hoặc parallelism.
- **Dùng giá trị mặc định mà không xác minh:** mặc định có thể thay đổi theo phiên bản thư viện hoặc wrapper; phải chứng minh giá trị thực thi.
- **Đưa hash thật vào hồ sơ:** tạo thêm bản sao dữ liệu nhạy cảm và không cần thiết cho mục đích chứng minh cấu hình.
- **Đưa pepper hoặc secret vào tệp đính kèm:** có thể làm lộ khóa; chỉ dùng bằng chứng tham chiếu và quyền truy cập đã làm sạch.
- **Không ghi thời điểm và môi trường:** người rà soát không thể biết bằng chứng áp dụng cho production hay staging và trong giai đoạn nào.
- **Không lưu checksum/manifest:** khó phát hiện thay đổi hoặc xác định nguồn gốc khi chuyển giao.
- **Không thu thập lại sau thay đổi:** evidence cũ không còn chứng minh cấu hình hiện tại.
- **Đánh dấu đạt khi có sai lệch chưa giải quyết:** phải ghi ngoại lệ, rủi ro, chủ sở hữu và thời hạn xử lý.

## 11. Tiêu chí hoàn tất evidence cấu hình

Một bộ evidence cấu hình password hashing có thể được xem là sẵn sàng cho rà soát khi:

- Phạm vi, môi trường, phiên bản dịch vụ, thời gian và yêu cầu được ghi rõ.
- Thuật toán, phiên bản thư viện và tham số KDF thực tế có thể đối chiếu với chính sách được phê duyệt.
- Có bằng chứng về cách tạo salt, xác minh mật khẩu và nhận diện hash cần nâng cấp.
- Có bằng chứng quản lý pepper/khóa nếu hệ thống sử dụng, nhưng không chứa key material hoặc secret.
- Cấu hình mong muốn được đối chiếu với cấu hình runtime và deployment record.
- Test report và benchmark có nguồn, thời điểm, điều kiện chạy và kết quả rõ ràng.
- Các yêu cầu được ánh xạ tới evidence cụ thể; sai lệch và ngoại lệ có người phụ trách, hạn xử lý.
- Manifest, checksum, nguồn gốc, phân loại dữ liệu và quyền truy cập được ghi nhận.
- Evidence đã được rà soát để loại bỏ mật khẩu, hash thật, token, pepper và dữ liệu cá nhân không cần thiết.
- Có quy tắc lưu giữ, cập nhật và thu thập lại khi cấu hình hoặc hệ thống thay đổi.

Evidence tốt giúp người đánh giá kiểm tra được cấu hình đang thực sự chạy, hiểu giới hạn của từng bằng chứng và truy nguyên mọi thay đổi. Duy trì quy trình này cùng quản lý cấu hình, kiểm thử và giám sát sẽ giúp chứng minh hệ thống password hashing được vận hành nhất quán theo chính sách bảo mật đã phê duyệt.
