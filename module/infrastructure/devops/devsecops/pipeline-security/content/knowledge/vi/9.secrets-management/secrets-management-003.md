# Chỉ cấp bí mật cho bước hoặc job thật sự cần

Secret trong pipeline CI/CD thường có quyền truy cập repository, package registry, cloud, cluster, hệ thống ký hoặc môi trường triển khai. Nếu cấp secret ở phạm vi quá rộng, mọi script và action chạy trong phạm vi đó có thể có cơ hội đọc hoặc sử dụng credential, kể cả những bước không cần đến nó. Một job kiểm thử bị sửa bởi mã từ pull request có thể làm lộ token registry nếu token được đưa vào toàn bộ job chỉ để một bước publish dùng sau đó.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, nguyên tắc cần áp dụng là **chỉ cấp bí mật cho bước hoặc job thật sự cần**. Mỗi secret cần có chủ sở hữu, mục đích, phạm vi tài nguyên, thời hạn và danh tính được phép sử dụng. Cấp quyền càng gần nơi sử dụng thì càng dễ giới hạn tác động, kiểm toán và thu hồi. Tuy nhiên, phạm vi bước chỉ có ý nghĩa khi nền tảng thực sự cô lập môi trường của bước; nếu các bước dùng chung process, workspace hoặc runner, phải đánh giá khả năng đọc dữ liệu còn sót lại và cân nhắc tách thành job riêng.

## 1. Xác định ai và bước nào thực sự cần secret

Trước khi cấu hình secret, lập bản đồ nhu cầu theo từng tác vụ trong pipeline. Không bắt đầu từ câu hỏi “workflow cần những secret nào?” mà hãy xác định từng bước cần làm gì, truy cập tài nguyên nào và bằng danh tính nào.

Ví dụ một pipeline phát hành có thể gồm:

- **Validate:** lint, unit test, static analysis và kiểm tra định dạng. Thường chỉ cần mã nguồn và dependency công khai; không cần secret production.
- **Dependency fetch:** tải package riêng tư. Chỉ cần credential đọc đúng registry/package và chỉ trong thời gian tải.
- **Build:** biên dịch và tạo artifact. Thường không cần credential cloud hoặc deploy; nếu cần tải dependency riêng tư thì tách bước tải hoặc cấp credential đọc trong phạm vi hẹp.
- **Sign:** ký artifact hoặc tạo attestation. Chỉ cần quyền gọi dịch vụ ký hoặc sử dụng khóa thông qua cơ chế được bảo vệ.
- **Publish:** ghi artifact vào registry. Chỉ cần quyền ghi vào repository/package cụ thể.
- **Deploy staging:** cập nhật đúng môi trường staging. Chỉ cần quyền triển khai staging và secret runtime liên quan.
- **Deploy production:** triển khai bản phát hành đã duyệt. Chỉ nhận quyền production sau khi thỏa điều kiện nhánh, artifact, security gate và phê duyệt.

| Tác vụ | Nhu cầu điển hình | Secret/quyền nên cấp |
|---|---|---|
| Lint và unit test | Đọc mã, chạy công cụ kiểm tra | Không cấp secret; dùng dữ liệu test tổng hợp |
| Quét secret và dependency | Đọc diff, lockfile, metadata package | Không cấp secret production; credential registry chỉ đọc nếu thực sự cần |
| Tải dependency riêng tư | Đọc một registry hoặc package cụ thể | Token chỉ đọc, scope nhỏ, thời hạn ngắn |
| Build và đóng gói | Đọc mã và công cụ build, ghi workspace | Không cấp quyền deploy; tránh credential dài hạn |
| Ký artifact | Gửi digest đến dịch vụ ký | Danh tính workload chỉ có quyền ký đối tượng được phép |
| Publish artifact | Ghi package/image vào registry đích | Quyền ghi đúng repository/package, không có quyền xóa hoặc quản trị registry nếu không cần |
| Deploy staging | Cập nhật tài nguyên staging | Role staging và secret của môi trường staging |
| Deploy production | Cập nhật tài nguyên production đã duyệt | Role production hẹp, cấp sau phê duyệt và có audit |

Một secret chỉ nên được gắn với tác vụ có lý do cụ thể. Nếu không xác định được bước nào cần secret và thao tác nào sẽ sử dụng nó, hãy xem lại thiết kế trước khi cấp.

## 2. Phân biệt phạm vi workflow, job và step

Nền tảng CI có thể cung cấp secret ở nhiều phạm vi: tổ chức, repository, môi trường, workflow, job hoặc step. Tên gọi và cơ chế kế thừa khác nhau, nhưng nguyên tắc là chọn phạm vi nhỏ nhất đáp ứng công việc.

- **Cấp tổ chức:** có thể chia sẻ cho nhiều repository. Chỉ dùng khi có nhu cầu thực sự dùng chung, chủ sở hữu rõ ràng và giới hạn repository được phép truy cập.
- **Cấp repository:** phù hợp với tích hợp chỉ phục vụ một repository. Không tự động có nghĩa mọi workflow đều nên dùng secret này.
- **Cấp môi trường:** gắn với staging hoặc production, thường có thể kết hợp điều kiện nhánh và phê duyệt. Secret production không nên được cấp cho job chạy trong môi trường khác.
- **Cấp workflow:** thuận tiện nhưng có thể làm secret xuất hiện trong nhiều job hơn mức cần thiết. Tránh đưa credential vào context chung nếu chỉ một job sử dụng.
- **Cấp job:** giới hạn secret vào job có nhiệm vụ cần nó. Mọi bước trong job có thể có khả năng truy cập môi trường hoặc workspace chung, nên vẫn cần xem xét action và script chạy trong job.
- **Cấp step:** nếu nền tảng hỗ trợ truyền secret riêng cho một bước, hãy chỉ đưa giá trị vào bước đó. Kiểm tra xem bước có dùng chung process, file, cache hoặc workspace với các bước khác hay không.

Không nên nhầm phạm vi lưu secret với phạm vi sử dụng secret. Một secret được lưu ở cấp repository vẫn có thể chỉ được tham chiếu trong một job. Ngược lại, secret lưu ở cấp môi trường có thể bị nhiều job trong môi trường đó sử dụng nếu policy không giới hạn thêm.

## 3. Tách job theo ranh giới tin cậy

Giới hạn secret ở cấp step là hữu ích, nhưng job riêng thường tạo ranh giới rõ hơn vì job có thể có runner, workspace, danh tính và quyền riêng. Khi một pipeline có bước xử lý mã không đáng tin và bước phát hành có secret, hãy tách chúng thành các job độc lập.

Một cấu trúc tham khảo:

```yaml
jobs:
  validate:
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-source
      - run-tests
      - run-static-analysis

  build:
    needs: validate
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-reviewed-revision
      - build-artifact
      - calculate-digest

  publish:
    needs: build
    permissions:
      artifact: write
    environment: staging
    secrets:
      registry_token: scoped-read-write-token
    steps:
      - download-artifact-by-digest
      - publish-artifact
```

Đây là YAML khái niệm để thể hiện cách phân tách; tên trường và cú pháp secret khác nhau theo nền tảng CI. Trong triển khai thực tế, cần cấu hình quyền job và cơ chế cấp secret tương ứng, đồng thời xác minh rằng artifact chuyển giữa các job được kiểm tra digest và nguồn gốc.

Các điểm quan trọng:

- Job `validate` không nhận secret, vì mã và test có thể do contributor kiểm soát.
- Job `build` chỉ tạo artifact từ revision đã được chấp nhận và không có quyền triển khai.
- Job `publish` chỉ nhận credential ghi registry khi cần publish và chỉ có quyền với đích được xác định.
- Job deploy cần được tách riêng theo môi trường, có phê duyệt và danh tính chỉ có quyền trên môi trường đó.
- Artifact giữa các job phải được định danh bằng digest; không tin tên file hoặc tag có thể bị thay thế.

Nếu nền tảng dùng chung một runner hoặc workspace giữa các job, đừng mặc định dữ liệu được cách ly. Ưu tiên runner dùng một lần, workspace mới và cơ chế tải artifact rõ ràng. Không tái sử dụng file credential, shell profile hoặc thư mục làm việc từ job không đáng tin.

## 4. Chỉ cấp secret sau khi kiểm tra nguồn kích hoạt

Nguồn kích hoạt quyết định mức độ tin cậy của mã sẽ chạy. Pull request từ fork, webhook ngoài tổ chức, workflow dispatch với tham số do người dùng nhập và job xử lý branch chưa được review cần được xem là không đáng tin.

Các quy tắc cơ bản:

- Không cấp secret production cho job kiểm tra pull request từ fork.
- Không để job xử lý mã chưa review có quyền ghi repository, publish artifact chính thức hoặc triển khai.
- Chỉ cấp secret sau khi workflow xác minh repository, nhánh, revision, trạng thái review và các điều kiện cần thiết.
- Dùng protected environment hoặc cơ chế tương đương để yêu cầu phê duyệt trước khi cấp secret production.
- Ràng buộc quyền lấy OIDC token và trust policy theo repository, workflow, nhánh và môi trường; không chỉ dựa vào tên tổ chức.
- Xác minh reusable workflow và action bên thứ ba trước khi cho phép chúng chạy trong job có secret.

Đặc biệt chú ý workflow có trigger chạy trong ngữ cảnh repository gốc nhưng checkout hoặc thực thi mã từ pull request không đáng tin. Quyền của trigger không làm mã pull request trở nên đáng tin. Không cấp secret cho job đó nếu mã được checkout có thể đọc hoặc sử dụng credential.

## 5. Dùng danh tính workload và credential ngắn hạn

Khi job cần truy cập cloud hoặc dịch vụ hỗ trợ federation, ưu tiên workload identity/OIDC thay vì lưu khóa dài hạn. Job chỉ cần quyền yêu cầu ID token khi thực hiện trao đổi danh tính; các job validate hoặc test không cần quyền đó thì không được cấp.

Trust policy ở hệ thống đích nên kiểm tra:

- Issuer chính xác và chữ ký hợp lệ.
- Audience dành riêng cho dịch vụ nhận token.
- Subject gắn với repository hoặc dự án cụ thể.
- Workflow, nhánh/tag và môi trường được phép.
- Thời hạn token và các claim bổ sung theo khả năng nền tảng.

Credential sau khi trao đổi cần có quyền tối thiểu và thời hạn phù hợp với job. Tách role đọc dependency, ghi artifact, ký và triển khai. Không dùng một role cloud rộng cho mọi job chỉ để cấu hình đơn giản.

OIDC không phải lý do để cấp token cho mọi bước. ID token cũng là bearer token trong thời hạn hiệu lực; tiến trình nào đọc được token có thể thử trao đổi nó. Hạn chế quyền yêu cầu token, tránh ghi token ra log và không cho mã không đáng tin chạy trong cùng job có quyền OIDC.

## 6. Giới hạn khả năng đọc secret trong step

Ngay cả trong một job đáng tin, chỉ bước cần secret mới nên nhận giá trị. Nếu nền tảng cho phép ánh xạ secret vào môi trường của một step, dùng phạm vi đó và gọi công cụ cố định. Không đặt toàn bộ secret vào biến toàn cục hoặc dump environment.

Ví dụ khái niệm:

```yaml
steps:
  - name: Validate
    run: run-tests

  - name: Publish
    env:
      REGISTRY_TOKEN: secret-reference-for-this-step
    run: publish-artifact

  - name: Verify result
    run: verify-published-digest
```

Ví dụ này chỉ mô tả ý định giới hạn phạm vi; cơ chế truyền secret cụ thể phụ thuộc nền tảng. Cần xác minh `REGISTRY_TOKEN` không được export ở cấp job và bước sau không thể đọc lại từ process, file tạm, shell history hoặc workspace.

Khi sử dụng secret:

- Truyền qua cơ chế secret injection được nền tảng hỗ trợ.
- Không ghép secret vào chuỗi lệnh, URL hoặc thông báo log.
- Tránh đối số dòng lệnh nếu hệ điều hành hoặc công cụ có thể hiển thị chúng trong danh sách tiến trình.
- Nếu cần file tạm, tạo với quyền đọc hạn chế, dùng thư mục riêng và xóa sau khi hoàn tất.
- Không ghi secret vào cache, artifact, file cấu hình được đóng gói hoặc output giữa các job.
- Tắt debug/trace có thể in biến môi trường hoặc lệnh đã mở rộng.
- Dùng action/plugin đã được kiểm tra; mã chạy cùng step có thể có khả năng truy cập secret được truyền vào step đó.

Masking trong log là biện pháp phụ trợ. Secret đã được mã hóa, cắt thành đoạn, biến đổi hoặc in qua định dạng khác có thể không được che. Cách bảo vệ hiệu quả là giảm số tiến trình có thể đọc secret.

## 7. Cô lập runner và workspace

Phạm vi secret không chỉ phụ thuộc cấu hình CI mà còn phụ thuộc môi trường thực thi. Runner self-hosted tồn tại lâu có thể giữ lại file tạm, credential helper, biến môi trường, process nền hoặc cache từ job trước. Nếu job không đáng tin và job có secret dùng chung runner, một job có thể ảnh hưởng đến job tiếp theo.

Áp dụng các kiểm soát:

- Dùng runner tạm thời hoặc môi trường thực thi mới cho job nhạy cảm.
- Tách runner pool cho pull request không đáng tin, build tin cậy và deploy.
- Không chạy job từ fork trên runner có quyền truy cập mạng nội bộ hoặc credential dùng chung.
- Làm sạch workspace, home directory tạm, credential helper và process sau job.
- Hạn chế mount Docker socket, host filesystem, privileged container và quyền quản trị runner.
- Hạn chế network egress để tiến trình có secret không thể tùy ý gửi dữ liệu ra ngoài.
- Kiểm soát cache theo nguồn tạo và mức tin cậy; không cho job không đáng tin ghi cache được job phát hành tin cậy sử dụng.

Nếu không thể dùng runner tạm thời, phải có bằng chứng rằng môi trường được làm sạch, credential đã bị thu hồi, tiến trình nền đã dừng và job sau không thể truy cập dữ liệu còn lại.

## 8. Secret theo môi trường và phê duyệt triển khai

Tách secret development, staging và production. Một credential staging không nên có quyền truy cập production; một token đọc registry không nên có quyền xóa package hoặc quản trị registry.

Đối với production:

1. Chỉ workflow release đã được bảo vệ mới đủ điều kiện yêu cầu credential.
2. Artifact phải được tạo từ revision đã review và có digest/provenance hợp lệ.
3. Security gate phải đạt theo policy; ngoại lệ cần lý do và phê duyệt có thời hạn.
4. Protected environment yêu cầu người có thẩm quyền phê duyệt trước khi secret hoặc role được cấp.
5. Job deploy chỉ nhận quyền trên tài nguyên production cần thay đổi.
6. Hệ thống ghi nhận danh tính, artifact digest, người phê duyệt, môi trường và kết quả.

Phê duyệt môi trường không thay thế trust policy ở cloud hoặc quyền tối thiểu. Nếu job được phê duyệt nhưng token có thể truy cập toàn bộ tài khoản cloud, tác động của lỗi workflow vẫn quá lớn.

## 9. Quản lý secret dùng chung và reusable workflow

Reusable workflow và action giúp chuẩn hóa quy trình, nhưng có thể mở rộng phạm vi secret nếu caller truyền toàn bộ secret hoặc workflow dùng lại được cấp quyền rộng. Chỉ truyền những secret được khai báo rõ ràng và cần cho tác vụ.

- Không dùng cơ chế chuyển tiếp toàn bộ secret nếu workflow chỉ cần một hoặc hai giá trị.
- Xác minh nguồn và revision của reusable workflow; pin theo commit hoặc phiên bản bất biến khi hỗ trợ.
- Ràng buộc ai có thể gọi workflow và ngữ cảnh nào được phép yêu cầu credential.
- Không để action bên thứ ba chạy trước bước kiểm tra nguồn trong job có secret.
- Kiểm tra permission token, biến môi trường và quyền filesystem mà workflow dùng lại kế thừa.
- Có chủ sở hữu, quy trình review và lịch đánh giá cho workflow/action dùng chung.

Secret cấp tổ chức cần được giới hạn repository được phép truy cập. Việc nhiều repository có thể nhìn thấy một secret không có nghĩa tất cả repository đều nên dùng nó. Ưu tiên credential riêng để thu hồi theo từng repository và giới hạn tác động.

## 10. Kiểm soát secret trong các bước phụ trợ

Các bước thường bị bỏ quên vẫn có thể đọc hoặc làm lộ secret:

- **Cache:** không lưu file credential, thư mục home hoặc token helper vào cache; cache key không nên chứa secret.
- **Artifact:** không upload workspace đầy đủ nếu workspace có file secret; chỉ chọn các file cần phát hành.
- **Log và test report:** loại bỏ header xác thực, connection string, biến môi trường và dữ liệu cá nhân.
- **Debug/diagnostic:** không dump process, environment, filesystem hoặc request body trong job có secret.
- **Container build:** không đưa secret vào build context, layer, image history hoặc cache; dùng secret mount được build engine hỗ trợ.
- **Deploy output:** không in manifest đã render nếu manifest chứa secret; kiểm soát quyền đọc log triển khai.
- **Thông báo và annotation:** không đưa secret vào thông báo PR, ticket, chat hoặc summary của workflow.

Sau mỗi job, rà soát những nơi có thể lưu lại dữ liệu: workspace, home directory, temporary directory, cache, artifact, log, crash dump và hệ thống telemetry.

## 11. Rotation và thu hồi theo phạm vi

Khi secret được cấp cho đúng workload và có chủ sở hữu, việc xoay vòng và thu hồi sẽ ít ảnh hưởng hơn. Mỗi secret cần có mục đích, owner, scope, ngày tạo, thời hạn, tần suất rotation và quy trình thu hồi.

- Ưu tiên credential ngắn hạn để giảm nhu cầu rotation thủ công.
- Tạo credential mới và xác minh hoạt động trước khi chuyển workload, nếu quy trình cho phép.
- Thu hồi credential cũ sau khi chuyển đổi; không giữ song song vô thời hạn.
- Khi một job hoặc repository không còn nhu cầu, gỡ quyền của nó thay vì chỉ xóa tham chiếu trong workflow.
- Khi nghi ngờ lộ secret, thu hồi hoặc rotate ngay, sau đó kiểm tra log sử dụng và các bản sao có thể tồn tại.
- Nếu credential được chia sẻ giữa nhiều repository, xác định toàn bộ nơi dùng trước khi thu hồi và ưu tiên tách credential sau sự cố.

Xóa secret khỏi file hiện tại không xóa nó khỏi lịch sử Git, fork, cache, log hoặc artifact. Credential đã xuất hiện ở nơi người khác có thể đọc cần được xem là đã lộ cho đến khi được thu hồi hoặc thay thế.

## 12. Kiểm thử và kiểm toán phạm vi secret

Rà soát cấu hình định kỳ và sau mỗi thay đổi workflow, runner, action/plugin hoặc quyền cloud. Với từng secret, xác minh:

1. Secret có owner và mục đích rõ ràng không?
2. Job/step nào thực sự tham chiếu secret?
3. Các job khác có thể đọc giá trị qua biến kế thừa, file, cache hoặc workspace không?
4. Job có xử lý mã không đáng tin hoặc action bên thứ ba không?
5. Credential có quyền vượt quá nhiệm vụ hoặc phạm vi môi trường không?
6. Token có thời hạn, rotation và thu hồi được không?
7. Log, artifact, cache và report có thể lưu secret không?
8. Audit có ghi được danh tính, job, secret reference, tài nguyên và hành động mà không lưu giá trị secret không?

Có thể kiểm tra bằng cách dùng secret thử nghiệm không nhạy cảm, xác nhận job không được cấp secret không thể đọc nó, và kiểm tra log/artifact không chứa giá trị. Không in secret thật để xác minh masking. Kết quả cần được lưu dưới dạng bằng chứng cấu hình và kết quả kiểm tra, không ghi giá trị credential.

## 13. Xử lý sự cố khi secret bị lộ

Khi nghi ngờ secret xuất hiện trong log, artifact hoặc job không đáng tin:

1. Xác định secret reference, owner, quyền, job và thời gian có thể bị ảnh hưởng.
2. Thu hồi hoặc xoay vòng credential; vô hiệu hóa session/token nếu hệ thống hỗ trợ.
3. Dừng workflow hoặc giới hạn quyền của job bị ảnh hưởng để ngăn việc tiếp tục sử dụng secret.
4. Kiểm tra audit log của secret manager và tài nguyên đích để xác định việc đọc/sử dụng credential.
5. Kiểm tra runner, workspace, cache, artifact, image layer, log và report để tìm bản sao.
6. Hạn chế quyền đọc hoặc loại bỏ bản sao theo quy trình ứng phó; bảo toàn bằng chứng cần thiết.
7. Cấp credential mới ở phạm vi nhỏ hơn, chỉ cho job cần thiết và xác minh không có đường rò rỉ tương tự.
8. Ghi nguyên nhân gốc, phạm vi tác động, quyết định xử lý và hành động ngăn tái diễn.

Nếu một job không đáng tin đã có khả năng đọc secret, hãy đánh giá credential là có thể bị lộ ngay cả khi log không hiển thị giá trị. Mã độc có thể gửi secret qua mạng mà không ghi vào log.

## 14. Checklist chỉ cấp secret khi cần

- [ ] Đã lập danh sách secret theo tác vụ, owner, scope, thời hạn và hệ thống đích.
- [ ] Job lint/test/scan không nhận secret nếu không có nhu cầu đã được phê duyệt.
- [ ] Job xử lý pull request từ fork không có secret production, token ghi hoặc quyền deploy.
- [ ] Secret được cấp ở phạm vi nhỏ nhất mà nền tảng hỗ trợ: step hoặc job cần sử dụng.
- [ ] Workflow không chuyển tiếp toàn bộ secret cho reusable workflow/action.
- [ ] Credential đọc dependency, ghi artifact, ký và deploy được tách riêng.
- [ ] Ưu tiên OIDC/workload identity và credential ngắn hạn.
- [ ] Trust policy ràng buộc issuer, audience, repository, workflow, nhánh và môi trường.
- [ ] Runner/workspace được cô lập và làm sạch; cache không làm rò rỉ dữ liệu giữa các mức tin cậy.
- [ ] Secret không xuất hiện trong log, process argument, artifact, cache, image hoặc report.
- [ ] Production secret chỉ được cấp sau security gate và phê duyệt môi trường.
- [ ] Có rotation, thu hồi, audit và quy trình ứng phó khi secret bị lộ.
- [ ] Có bằng chứng rằng job không cần secret không thể đọc hoặc sử dụng nó.

## 15. Hồ sơ cần lưu để kiểm toán

Với mỗi secret và pipeline, duy trì hồ sơ không chứa giá trị bí mật:

1. **Danh mục secret:** reference/name, owner, mục đích, nguồn lưu, scope, hệ thống đích và phân loại.
2. **Ma trận job/step:** job hoặc step nào được cấp, lý do, trigger hợp lệ và thời gian sử dụng.
3. **Quyền hiệu lực:** permission của token/role, repository, resource, environment và thời hạn credential.
4. **Bằng chứng cô lập:** runner pool, workspace, cache policy, cleanup và cách xử lý mã không đáng tin.
5. **Bằng chứng kiểm tra:** kết quả secret scan, test truy cập âm, kiểm tra log/artifact và phê duyệt ngoại lệ.
6. **Vòng đời:** ngày tạo, lần rotation gần nhất, hạn dùng, lần thu hồi và người thực hiện.
7. **Sự kiện sử dụng:** danh tính workload, workflow run ID, secret reference, tài nguyên đích và kết quả truy cập.

Rà soát lại khi thêm job, action, reusable workflow, runner, secret hoặc môi trường mới. Cấp bí mật đúng bước và đúng job giúp giảm số tiến trình có thể đọc credential, giới hạn tác động khi mã bị xâm nhập và tạo bằng chứng rõ ràng cho việc kiểm toán pipeline CI/CD.
