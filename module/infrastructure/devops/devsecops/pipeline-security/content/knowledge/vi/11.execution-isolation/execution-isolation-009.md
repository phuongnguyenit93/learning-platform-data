# Dịch vụ phụ trợ trong job và phạm vi chia sẻ dữ liệu

Một job CI/CD không chỉ chạy script chính. Để kiểm thử hoặc build, job có thể khởi động database, cache, message broker, service giả lập, browser automation, proxy hoặc container hỗ trợ. Các thành phần này thường được gọi là dịch vụ phụ trợ, service container hoặc sidecar. Chúng giúp tạo môi trường kiểm thử gần với thực tế, nhưng cũng mở thêm đường truy cập mạng, dữ liệu, credential và tài nguyên của runner.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xác định chính xác dịch vụ phụ trợ chia sẻ gì với job và với những job khác. Một service container có thể dùng chung mạng với job, nhận dữ liệu qua cổng được ánh xạ, hoặc được gắn volume nếu cấu hình cho phép. Các bước trong cùng job có thể dùng chung workspace, biến môi trường hoặc cache. Một runner tự quản lý có thể giữ lại dữ liệu sau khi job kết thúc. Vì vậy, không được xem sidecar là ranh giới bảo mật tự động; mức cô lập thực tế phụ thuộc cấu hình nền tảng và runner.

## 1. Dịch vụ phụ trợ trong job là gì?

Dịch vụ phụ trợ là tiến trình hoặc thành phần hạ tầng được khởi chạy để hỗ trợ một bước kiểm tra, build hoặc triển khai. Ví dụ thường gặp:

- **Database kiểm thử:** PostgreSQL, MySQL hoặc một cơ sở dữ liệu tương thích để chạy migration và integration test.
- **Cache hoặc key-value store:** Redis hoặc dịch vụ tương tự để kiểm tra cache, session và hàng đợi.
- **Message broker:** thành phần nhận và phát sự kiện để kiểm tra xử lý bất đồng bộ.
- **Service giả lập:** mock API, emulator hoặc stub mô phỏng hệ thống bên ngoài.
- **Browser/test service:** browser automation, Selenium/WebDriver hoặc dịch vụ kiểm thử giao diện.
- **Proxy và gateway:** thành phần hỗ trợ kiểm thử kết nối, xác thực hoặc định tuyến.
- **Agent phụ trợ:** scanner, collector, telemetry agent hoặc công cụ kiểm tra chạy cùng job.

Các thành phần này có thể chạy dưới dạng container, process trên runner, pod trong Kubernetes hoặc dịch vụ dùng chung bên ngoài. Cần phân biệt rõ loại triển khai vì cách chia sẻ mạng, filesystem và vòng đời khác nhau.

| Loại | Cách hoạt động | Phạm vi cần kiểm tra |
|---|---|---|
| Service container/sidecar | Container phụ trợ được nền tảng CI khởi chạy cùng job. | Network namespace, port mapping, image, user, volume, capability và lifecycle. |
| Process cục bộ trên runner | Job khởi chạy daemon hoặc executable trực tiếp trên máy thực thi. | User OS, process tree, socket, file tạm, cổng lắng nghe và dữ liệu còn lại. |
| Dịch vụ dùng chung bên ngoài | Job kết nối đến database, cache, broker hoặc API ở hạ tầng riêng. | Danh tính kết nối, network policy, tenant, dữ liệu dùng chung và quyền truy cập chéo. |
| Pod hoặc workload phụ trợ | Job tương tác với container/pod do orchestrator tạo. | Namespace, service account, network policy, volume, RBAC và quyền trên cluster. |

## 2. Vẽ ranh giới chia sẻ trước khi cấu hình

Đối với mỗi dịch vụ phụ trợ, xác định các ranh giới sau:

1. **Ranh giới tiến trình:** tiến trình nào có thể gửi lệnh, đọc biến môi trường hoặc điều khiển service?
2. **Ranh giới mạng:** job và service dùng chung network namespace hay kết nối qua cổng được ánh xạ? Cổng có thể truy cập từ host hoặc job khác không?
3. **Ranh giới filesystem:** service có mount workspace, thư mục home, socket hoặc host path không? Job có đọc được file cấu hình của service không?
4. **Ranh giới dữ liệu:** database, cache hoặc broker chứa dữ liệu của job nào? Có namespace, database/schema, key prefix hoặc tenant riêng không?
5. **Ranh giới danh tính:** service chạy dưới user/service account nào? Credential nào được cấp và ai có thể đọc chúng?
6. **Ranh giới vòng đời:** service được tạo và hủy lúc nào? Volume, log, snapshot hoặc dữ liệu còn tồn tại sau job không?
7. **Ranh giới tài nguyên:** service có giới hạn CPU, memory, disk, process và network không? Một job có thể làm ảnh hưởng runner hoặc job khác không?

Sơ đồ cần thể hiện cả luồng dữ liệu và luồng quyền. Ví dụ, job có thể kết nối database qua localhost hoặc tên service trên mạng riêng, trong khi credential database được inject qua biến môi trường. Hai luồng này có thể có phạm vi chia sẻ khác nhau.

## 3. Phạm vi chia sẻ mạng và cổng

Service container thường cần giao tiếp với job chính. Một số nền tảng tạo mạng riêng cho job và service; một số nền tảng ánh xạ cổng container ra host; cách định tuyến phụ thuộc runner và cấu hình. Cần xác minh hành vi thực tế thay vì giả định service chỉ có thể được job dự kiến truy cập.

Các kiểm soát nên áp dụng:

- Chỉ mở cổng cần thiết cho job; không publish cổng database hoặc broker ra mạng rộng nếu không cần.
- Ưu tiên network riêng theo job hoặc namespace riêng, có policy giới hạn nguồn và đích.
- Không dùng host networking hoặc chia sẻ network namespace nếu không có lý do rõ ràng.
- Ràng buộc service lắng nghe trên interface phù hợp; tránh bind vào mọi interface khi chỉ cần truy cập nội bộ.
- Giới hạn outbound network của service và job theo danh sách đích cần thiết.
- Không để service phụ trợ truy cập mạng quản trị, metadata endpoint hoặc hệ thống production nếu không cần.
- Xác minh cổng ánh xạ không xung đột và không thể bị job khác chiếm hoặc truy cập ngoài dự kiến.
- Dùng TLS và xác thực khi dữ liệu hoặc credential đi qua mạng có thể bị quan sát; không dựa riêng vào việc cổng nằm trong mạng nội bộ.

Không dùng một database kiểm thử có cổng mở trên runner dùng chung cho nhiều job nếu không có cách xác định và cô lập từng client. Khi buộc phải dùng dịch vụ dùng chung, cần tenant hoặc database riêng, credential riêng, network policy và cơ chế dọn dữ liệu rõ ràng.

## 4. Phạm vi filesystem, workspace và volume

Service container không tự động có quyền đọc workspace của job. Quyền đó thường xuất hiện khi cấu hình mount volume, chia sẻ socket hoặc chạy process cùng host. Mount rộng có thể làm service đọc mã nguồn, file cấu hình, secret tạm hoặc artifact; chiều ngược lại, job có thể sửa file service sử dụng.

Hãy rà soát:

- Có mount toàn bộ workspace vào service hay chỉ một thư mục dữ liệu cần thiết?
- Volume có quyền ghi không? Có thể dùng read-only mount cho cấu hình và dữ liệu không cần sửa không?
- Có mount `/var/run/docker.sock`, container runtime socket, host root hoặc thư mục home không?
- File secret có nằm trong thư mục được mount hoặc được service đọc không?
- Service có thể tạo symlink hoặc file ngoài đường dẫn dự kiến không?
- Volume được xóa sau job hay giữ lại giữa các lần chạy?
- Runner cleanup có thực sự xóa volume, container, process và file tạm không?

Chỉ mount đường dẫn cần thiết. Không chia sẻ host filesystem hoặc socket quản trị cho service phụ trợ thông thường. Nếu cần chia sẻ dữ liệu, tạo thư mục riêng với quyền tối thiểu và không đặt secret ngoài phạm vi sử dụng trong đó. Dùng volume tạm theo job và xóa sau khi hoàn tất.

Workspace giữa các bước của cùng một job thường được chia sẻ để chuyển mã và kết quả build. Vì vậy, một bước chạy mã không đáng tin có thể để lại file, script hoặc cấu hình ảnh hưởng bước sau. Với job có secret hoặc quyền phát hành, tách bước xử lý mã không đáng tin sang job riêng, dùng artifact đã kiểm tra để chuyển dữ liệu cần thiết.

## 5. Phạm vi chia sẻ dữ liệu trong database, cache và broker

Dịch vụ phụ trợ có thể chứa dữ liệu nhạy cảm dù chỉ phục vụ kiểm thử. Dữ liệu mẫu có thể bao gồm thông tin cá nhân, token giả, bản dump được sao chép từ production hoặc kết quả kiểm thử có thông tin nội bộ.

### Database kiểm thử

- Tạo database/schema riêng cho mỗi job hoặc mỗi lần chạy nếu có thể.
- Dùng user riêng với quyền chỉ trên database/schema đó; không dùng tài khoản quản trị chung.
- Ưu tiên dữ liệu tổng hợp hoặc đã ẩn danh; không sao chép production nếu chưa có phê duyệt và biện pháp bảo vệ.
- Chạy migration bằng quyền cần thiết trong thời gian ngắn; tài khoản ứng dụng test không cần quyền quản trị server.
- Xóa database hoặc volume sau job; không tái sử dụng dữ liệu giữa repository hoặc mức tin cậy khác nhau.
- Tránh ghi connection string đầy đủ hoặc dữ liệu nhạy cảm vào log test.

### Cache và key-value store

- Tách namespace, database index hoặc key prefix theo job/repository; credential đọc/ghi cần giới hạn tương ứng.
- Không lưu token, session thật hoặc secret vào cache có thể được chia sẻ giữa job.
- Kiểm soát ai có thể ghi cache; dữ liệu do job không đáng tin tạo không được tự động tin cậy trong job phát hành.
- Đặt TTL và chính sách xóa; không để dữ liệu nhạy cảm tồn tại lâu hơn nhu cầu.

### Message broker

- Tách topic, queue hoặc virtual host theo job/môi trường.
- Cấp credential publish/consume riêng và chỉ cho topic cần thiết.
- Không đưa dữ liệu production hoặc thông tin xác thực thật vào message kiểm thử.
- Dọn queue và message sau khi test; đặt retention ngắn và giới hạn quyền đọc log.

## 6. Danh tính và secret của dịch vụ phụ trợ

Service container có thể cần mật khẩu khởi tạo, token API hoặc credential truy cập tài nguyên. Không đặt secret cố định trong Dockerfile, image, command line, file cấu hình được commit hoặc giá trị mặc định của image. Dùng secret manager hoặc cơ chế injection của CI để cấp credential thử nghiệm có phạm vi nhỏ và thời hạn ngắn.

Một số nguyên tắc:

- Mỗi job hoặc lần chạy có credential riêng; tránh dùng chung mật khẩu giữa repository hoặc môi trường.
- Chỉ cấp credential cho bước khởi tạo hoặc kiểm thử thực sự cần nó.
- Service không cần gọi cloud hoặc registry thì không cấp workload identity/OIDC.
- Nếu service cần xác thực với job, dùng credential riêng, giới hạn vào đúng service và hủy sau job.
- Không truyền secret cho action/plugin không cần sử dụng hoặc cho mã pull request không đáng tin.
- Tắt log cấu hình có thể in biến môi trường, password hoặc token.
- Không đưa secret vào health check command, label, annotation, URL hoặc tên container.
- Thu hồi credential khi job kết thúc nếu hệ thống hỗ trợ; nếu không, dùng credential thử nghiệm tự hết hạn hoặc chỉ có giá trị trong môi trường tạm.

Service và job có thể chia sẻ cùng network nhưng không nên chia sẻ cùng danh tính. Job cần truy cập database test không có nghĩa service database cần quyền đọc repository hoặc gọi cloud API.

## 7. Chọn image và cấu hình service an toàn

Image service là mã được thực thi trên runner. Nếu image bị thay thế hoặc chứa công cụ không cần thiết, nó có thể tác động đến job, dữ liệu và mạng. Áp dụng các kiểm soát chuỗi cung ứng tương tự image build của ứng dụng:

- Lấy image từ registry được phê duyệt và xác minh nguồn phát hành.
- Pin image bằng digest bất biến thay vì tag có thể di chuyển cho pipeline nhạy cảm.
- Quét lỗ hổng và cập nhật image định kỳ; có chủ sở hữu cho image dùng chung.
- Chạy bằng user không phải root khi service hỗ trợ.
- Dùng filesystem read-only nếu phù hợp; cấp volume ghi riêng cho dữ liệu cần thiết.
- Loại bỏ Linux capabilities không cần, không chạy privileged và không mount socket host.
- Giới hạn CPU, memory, disk, process và thời gian hoạt động.
- Không tải script khởi tạo không được xác minh rồi chạy với quyền cao.

Nếu service image do nhóm nội bộ duy trì, quản lý Dockerfile, dependency, build workflow, digest và quy trình phát hành như một artifact phần mềm khác. Khi image thay đổi, review ảnh hưởng đến quyền, port, volume và dữ liệu được chia sẻ.

## 8. Health check, khởi tạo và thứ tự thực thi

Job có thể bắt đầu trước khi service sẵn sàng. Nếu script test kết nối quá sớm, nhóm thường tăng timeout hoặc retry; nhưng retry không kiểm soát có thể che giấu service lỗi hoặc làm tải tăng cao.

- Dùng health check kiểm tra khả năng phục vụ thực tế, không chỉ việc process đang chạy.
- Chờ service đạt trạng thái healthy trước khi chạy test.
- Đặt timeout và số lần retry có giới hạn, có backoff phù hợp.
- Khởi tạo database/schema bằng migration có thể lặp an toàn và ghi nhận phiên bản schema.
- Không đặt secret trong nội dung health check hoặc log khởi tạo.
- Khi service không sẵn sàng, dừng job với thông báo không chứa dữ liệu nhạy cảm.
- Xác định rõ service nào phải dừng trước, volume nào cần xóa và log nào cần lưu làm bằng chứng.

Không coi việc health check thành công là bằng chứng service an toàn. Health check chỉ cho biết một điều kiện hoạt động; quyền, image, network và dữ liệu vẫn cần được kiểm soát riêng.

## 9. Cô lập giữa job, repository và mức tin cậy

Một runner dùng chung có thể chạy nhiều job theo thời gian. Nếu service, volume, network hoặc cache không được dọn dẹp đúng, dữ liệu của job trước có thể ảnh hưởng job sau. Nguy cơ tăng khi job từ fork và job phát hành tin cậy dùng chung hạ tầng.

Nên áp dụng:

- Runner dùng một lần hoặc VM/container mới cho job xử lý mã không đáng tin và job có secret.
- Tách runner pool theo repository hoặc mức tin cậy khi có yêu cầu truy cập khác nhau.
- Tạo service, network và volume riêng cho mỗi job; tránh tên hoặc cổng cố định có thể va chạm.
- Không dùng dịch vụ phụ trợ dùng chung giữa pull request từ fork và job phát hành.
- Dọn container, network, volume, process và file tạm sau khi job hoàn tất, kể cả khi job thất bại hoặc bị hủy.
- Kiểm tra cleanup khi runner bị mất kết nối hoặc job bị terminate bất thường.
- Không để cache hoặc artifact từ job không đáng tin được dùng như đầu vào thực thi cho job đặc quyền nếu chưa xác minh digest và nguồn.

Nếu dịch vụ bên ngoài bắt buộc phải dùng chung, tạo tenant hoặc schema riêng, credential riêng, network policy và giới hạn quota. Định kỳ xác minh dữ liệu của job này không thể được đọc hoặc sửa bởi job khác.

## 10. Giới hạn tài nguyên và chống ảnh hưởng chéo

Service phụ trợ có thể làm cạn tài nguyên hoặc gây gián đoạn runner. Test lỗi, truy vấn nặng, vòng lặp message hoặc log tăng không giới hạn có thể ảnh hưởng job khác và làm chậm quá trình phát hành.

- Đặt CPU, memory, disk và process limit cho từng service.
- Giới hạn thời gian job và thời gian service tồn tại.
- Giới hạn kích thước log, artifact test và dữ liệu seed.
- Dùng quota riêng cho database, cache và broker dùng chung.
- Theo dõi mức sử dụng tài nguyên và cảnh báo khi vượt ngưỡng.
- Giới hạn concurrency để tránh nhiều job cùng khởi chạy service nặng trên một runner.
- Dùng retry có giới hạn và tránh vòng lặp vô hạn khi service không sẵn sàng.

Không để service kiểm thử có thể truy cập hoặc làm ảnh hưởng hệ thống production chỉ vì dùng chung network hoặc credential. Tách tài khoản, network và quota theo môi trường.

## 11. Ví dụ mô hình job với database phụ trợ

Sơ đồ dưới đây minh họa một job integration test có database tạm. Database chỉ phục vụ job đó, nhận credential kiểm thử riêng và không truy cập production. Artifact hoặc báo cáo được đưa ra ngoài sau khi đã loại bỏ dữ liệu nhạy cảm.

```mermaid
flowchart TD
    A[CI job starts] --> B[Create isolated runner context]
    B --> C[Start pinned database service]
    C --> D[Private job network + mapped internal port]
    D --> E[Create per-job database and test user]
    E --> F[Run integration tests]
    F --> G[Sanitize test output]
    G --> H[Publish test report]
    H --> I[Stop service and delete volume/network]
    I --> J[Runner cleanup and audit]
```

Ví dụ cấu hình khái niệm:

```yaml
job:
  runner: ephemeral
  services:
    database:
      image: approved-registry/database@sha256:fixed-digest
      user: non-root
      network: job-private
      ports:
        - internal: 5432
      volumes:
        data: per-job-temporary-volume
      limits:
        memory: bounded
        cpu: bounded
      credentials:
        source: short-lived-test-secret
  steps:
    - create-per-job-schema
    - run-integration-tests
    - sanitize-and-upload-report
  cleanup:
    always:
      - stop-service
      - remove-volume-and-network
      - remove-temporary-credentials
```

Đây là cấu hình minh họa, không phải schema chạy trực tiếp trên một nền tảng CI. Trong triển khai thật, xác minh cách nền tảng tạo network, ánh xạ port, mount volume, inject secret và thực thi cleanup. Nếu cleanup không chạy khi job bị hủy, cần cơ chế thu gom tài nguyên ở cấp runner/orchestrator.

## 12. Kiểm tra phạm vi chia sẻ dữ liệu

Với từng service, thực hiện các câu hỏi sau:

1. Job nào có thể kết nối đến service và qua cổng nào?
2. Service có thể kết nối ra những mạng hoặc endpoint nào?
3. Có volume, socket hoặc host path nào được chia sẻ không?
4. Dữ liệu nào được ghi vào database, cache, queue, log hoặc volume?
5. Job khác hoặc repository khác có thể đọc dữ liệu đó không?
6. Secret và danh tính nào được service hoặc job sử dụng?
7. Image có nguồn rõ ràng, digest cố định và được quét không?
8. Service chạy bằng user và capability nào; có giới hạn tài nguyên không?
9. Dữ liệu và credential được xóa hoặc hết hạn khi nào?
10. Cleanup có hoạt động khi job lỗi, timeout, bị hủy hoặc runner mất kết nối không?

Nên kiểm tra bằng dữ liệu tổng hợp và credential thử nghiệm. Có thể tạo hai job với định danh riêng để xác minh job này không truy cập được database, volume hoặc cache của job kia. Không dùng dữ liệu khách hàng hoặc credential production để kiểm thử ranh giới.

## 13. Checklist dịch vụ phụ trợ trong job

- [ ] Đã lập danh sách database, cache, broker, mock service, proxy và agent phụ trợ.
- [ ] Mỗi service có mục đích, owner, image/source và job sử dụng rõ ràng.
- [ ] Image được pin theo digest khi phù hợp, quét và chạy với quyền tối thiểu.
- [ ] Network và port chỉ mở cho job cần thiết; không dùng host networking tùy tiện.
- [ ] Outbound network bị giới hạn; service không truy cập production hoặc metadata endpoint ngoài nhu cầu.
- [ ] Volume chỉ mount thư mục cần thiết; không chia sẻ host socket hoặc filesystem rộng.
- [ ] Database/cache/broker có namespace hoặc dữ liệu riêng theo job.
- [ ] Dữ liệu test là tổng hợp/đã ẩn danh; không dùng bản sao production không được phê duyệt.
- [ ] Credential riêng, scope nhỏ, thời hạn ngắn và chỉ cấp cho bước cần.
- [ ] Job xử lý mã không đáng tin không dùng chung service hoặc runner có secret phát hành.
- [ ] CPU, memory, disk, process, log và thời gian chạy có giới hạn.
- [ ] Health check và timeout được cấu hình; retry có giới hạn.
- [ ] Cleanup dừng service, xóa volume/network và thu hồi credential kể cả khi job thất bại.
- [ ] Cache, artifact, log và báo cáo không chứa secret hoặc dữ liệu nhạy cảm ngoài dự kiến.
- [ ] Có kiểm thử truy cập âm giữa các job/repository và bằng chứng audit.

## 14. Hồ sơ cần lưu để kiểm toán

Với mỗi dịch vụ phụ trợ, lưu hồ sơ gồm:

1. **Danh mục service:** tên, chức năng, owner, image/digest hoặc nguồn cài đặt, job và repository sử dụng.
2. **Bản đồ mạng:** network, port, nguồn/đích được phép, outbound policy và cơ chế xác thực.
3. **Bản đồ dữ liệu:** volume, database/schema, cache namespace, queue/topic, log, retention và cleanup.
4. **Danh tính và quyền:** user/service account, secret reference, scope, thời hạn và quy trình thu hồi.
5. **Cấu hình cô lập:** runner pool, network/volume policy, capability, resource limit và lifecycle.
6. **Bằng chứng kiểm tra:** kết quả quét image, health check, test truy cập âm, cleanup test và audit log.
7. **Ngoại lệ:** lý do dùng dịch vụ chung, phạm vi ảnh hưởng, người phê duyệt, biện pháp bù và ngày đánh giá lại.

Rà soát lại khi đổi image, thêm cổng, mount volume, thay đổi runner, dùng cache chung hoặc chuyển từ dịch vụ tạm sang dịch vụ dùng chung. Dịch vụ phụ trợ chỉ an toàn khi phạm vi chia sẻ mạng, filesystem, dữ liệu, danh tính và vòng đời được xác định, giới hạn và kiểm chứng rõ ràng.
