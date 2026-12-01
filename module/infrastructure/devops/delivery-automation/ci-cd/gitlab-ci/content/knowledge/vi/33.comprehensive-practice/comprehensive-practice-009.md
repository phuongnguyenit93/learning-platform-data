# Mô phỏng lỗi, hủy, thử lại và quay lui để kiểm chứng hợp đồng pipeline

Một pipeline đáng tin cậy phải thể hiện đúng trạng thái của phần mềm sau mỗi lần chạy. Khi kiểm thử thất bại, pipeline không được triển khai bản build đó. Khi một job bị hủy, pipeline không được báo hoàn tất thành công. Khi thử lại, hệ thống không được phát hành trùng hoặc tạo thêm side effect ngoài dự kiến. Khi bản triển khai không đạt kiểm tra, quy trình quay lui phải khôi phục đúng phiên bản đã được xác nhận trước đó.

Bài thực hành này xây dựng một pipeline staging có chủ đích mô phỏng lỗi tại các điểm khác nhau. Người học chạy pipeline bình thường, gây lỗi ở bước kiểm tra, mô phỏng triển khai lỗi, hủy một job đang chờ, quan sát retry của Runner và kiểm chứng rollback. Các ví dụ thuộc module GitLab CI/CD, sử dụng **.gitlab-ci.yml**, job, stage, **needs**, artifact, **retry**, **interruptible**, **resource_group** và environment.

## 1. Xác định hợp đồng pipeline

Hợp đồng pipeline là tập hợp điều kiện đầu vào, kết quả đầu ra và hành vi bắt buộc của quy trình tự động. Nó giúp nhóm trả lời được: pipeline được phép chạy với loại thay đổi nào, mỗi giai đoạn tạo ra gì, khi nào được triển khai, lỗi nào được thử lại và phiên bản nào phải được khôi phục khi xác minh thất bại.

Trong bài này, hợp đồng có các phần sau:

| Thành phần | Điều kiện cần kiểm chứng |
| --- | --- |
| Đầu vào | Mỗi lần chạy gắn với một commit SHA, pipeline ID và môi trường đích xác định |
| Build/package | Tạo một artifact có định danh và checksum; các bước sau dùng lại artifact này |
| Kiểm thử | Chỉ cho phép triển khai khi các kiểm tra bắt buộc thành công |
| Triển khai | Triển khai đúng artifact của pipeline hiện tại; các lần triển khai cùng môi trường được tuần tự hóa |
| Xác minh | Kiểm tra ứng dụng thực sự hoạt động sau khi triển khai |
| Lỗi | Job thất bại phải được thể hiện là thất bại; các giai đoạn phụ thuộc không được tiếp tục như thể đã thành công |
| Hủy | Pipeline mang trạng thái canceled; việc hủy không được coi là rollback hoặc bằng chứng rằng môi trường đã trở về phiên bản cũ |
| Thử lại | Chỉ retry lỗi có khả năng tạm thời; thao tác có side effect phải idempotent |
| Quay lui | Khôi phục bản phát hành ổn định trước đó và xác minh lại môi trường |

Chuỗi trạng thái thành công:

~~~mermaid
flowchart TD
    A[Validate đầu vào] --> B[Package artifact]
    B --> C[Test artifact]
    C --> D[Deploy staging]
    D --> E[Smoke test]
    E --> F[Verified]
    B -. lỗi .-> X[Pipeline failed]
    C -. lỗi .-> X
    D -. lỗi sau thay đổi .-> R[Rollback có kiểm tra]
    E -. lỗi .-> R
    R --> G[Đã quay lui và xác minh]
~~~

Kết quả **Verified** chỉ được ghi nhận khi bước kiểm tra sau triển khai thành công. Một job deploy kết thúc với exit code 0 chưa đủ chứng minh ứng dụng sẵn sàng phục vụ người dùng.

## 2. Chuẩn bị môi trường thực hành

Tạo một branch thực hành riêng trong repository GitLab CI/CD. Dùng môi trường staging hoặc một namespace thử nghiệm có thể khôi phục. Không mô phỏng lỗi bằng cách làm hỏng môi trường production hoặc xóa dữ liệu thật.

Pipeline mẫu dưới đây dùng một file release manifest nhỏ để minh họa cách truyền định danh artifact giữa các job. Trong dự án thực tế, thay bước tạo manifest bằng lệnh build và publish package hoặc container image. Manifest nên ghi commit SHA, pipeline ID và định danh bất biến của artifact, chẳng hạn image digest dạng **registry.example.com/app@sha256:...**.

Các script **ci/deploy.sh**, **ci/smoke-test.sh** và **ci/rollback.sh** trong ví dụ là script do repository cung cấp. Chúng cần gọi hệ thống triển khai thực tế, đọc trạng thái release và trả exit code chính xác. Cú pháp tham số được dùng như hợp đồng minh họa cho các script đó, không phải lệnh tích hợp sẵn của GitLab.

## 3. Pipeline mẫu có điểm mô phỏng lỗi

Khai báo biến **FAILURE_POINT** để chọn vị trí gây lỗi. Giá trị mặc định **none** chạy luồng bình thường. Chỉ dùng biến mô phỏng này trong branch và môi trường thử nghiệm; không cho phép pipeline không tin cậy điều khiển thao tác trên môi trường thật.

~~~yaml
image: alpine:3.21

stages:
  - validate
  - package
  - test
  - deploy
  - verify
  - rollback

variables:
  FAILURE_POINT: "none"

validate_contract:
  stage: validate
  interruptible: true
  script:
    - test -n "$CI_COMMIT_SHA"
    - test -n "$CI_PIPELINE_ID"
    - |
      if [ "$FAILURE_POINT" = "validate" ]; then
        echo "Mô phỏng lỗi hợp đồng đầu vào" >&2
        exit 1
      fi

package_release:
  stage: package
  interruptible: true
  script:
    - mkdir -p dist
    - printf 'commit=%s\npipeline=%s\n' "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" > dist/release.txt
    - sha256sum dist/release.txt > dist/release.sha256
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

test_contract:
  stage: test
  needs:
    - job: package_release
      artifacts: true
  interruptible: true
  retry:
    max: 1
    when: runner_system_failure
  script:
    - test -s dist/release.txt
    - sha256sum -c dist/release.sha256
    - |
      if [ "$FAILURE_POINT" = "test" ]; then
        echo "Mô phỏng kiểm thử artifact thất bại" >&2
        exit 1
      fi

cancel_probe:
  stage: test
  rules:
    - if: '$FAILURE_POINT == "cancel"'
    - when: never
  interruptible: true
  script:
    - echo "Job đang chờ; hãy hủy pipeline trong giao diện GitLab"
    - sleep 300

deploy_staging:
  stage: deploy
  needs:
    - job: package_release
      artifacts: true
    - job: test_contract
      artifacts: false
    - job: cancel_probe
      artifacts: false
      optional: true
  resource_group: staging
  interruptible: false
  environment:
    name: staging
  script:
    - test -s dist/release.txt
    - ./ci/deploy.sh staging dist/release.txt
    - |
      if [ "$FAILURE_POINT" = "deploy" ]; then
        echo "Mô phỏng lỗi sau khi lệnh triển khai đã cập nhật staging" >&2
        exit 1
      fi

verify_staging:
  stage: verify
  needs:
    - job: deploy_staging
      artifacts: false
  interruptible: true
  script:
    - ./ci/smoke-test.sh staging
    - |
      if [ "$FAILURE_POINT" = "verify" ]; then
        echo "Mô phỏng lỗi xác minh sau triển khai" >&2
        exit 1
      fi

rollback_staging:
  stage: rollback
  when: on_failure
  resource_group: staging
  script:
    - ./ci/rollback.sh staging --only-if-pipeline "$CI_PIPELINE_ID"
    - ./ci/smoke-test.sh staging
~~~

Trong pipeline này:

- **package_release** tạo manifest và checksum; artifact được lưu để các job sau tải lại.
- **test_contract** kiểm tra artifact đúng và còn nguyên vẹn. Job chỉ retry một lần khi Runner báo lỗi hệ thống.
- **cancel_probe** chỉ được tạo khi **FAILURE_POINT=cancel**, giúp người học có thời gian hủy pipeline trong khi job đang chạy.
- **deploy_staging** nhận artifact từ **package_release**, đồng thời chờ **test_contract** thành công. Dependency tùy chọn **cancel_probe** khiến deploy chờ job này khi chế độ hủy được bật, nhưng không làm pipeline lỗi khi job không được tạo. **resource_group: staging** ngăn nhiều job triển khai cùng môi trường chạy đồng thời.
- **verify_staging** kiểm tra ứng dụng sau triển khai.
- **rollback_staging** chạy khi pipeline thất bại. Script rollback phải kiểm tra deployment history và chỉ khôi phục nếu pipeline hiện tại đã thay đổi môi trường. Nếu lỗi xảy ra trước deploy, script trả thành công và ghi rõ không có thay đổi cần quay lui.

**rollback_staging** cần tra cứu bản phát hành ổn định trước đó từ hệ thống quản lý deployment hoặc metadata release. Không lấy một tag mutable như **latest** làm phiên bản rollback. Hãy lưu image digest hoặc định danh artifact bất biến của bản đã xác minh.

Job rollback trong ví dụ không khai báo **environment** để tránh ghi một deployment giả vào lịch sử GitLab khi guard xác định pipeline chưa thay đổi staging và chỉ thực hiện no-op. Script rollback cần ghi sự kiện quay lui thực tế vào deployment history của nền tảng đích.

## 4. Kiểm chứng luồng thành công

Chạy pipeline với **FAILURE_POINT=none**. Theo dõi từng job trong pipeline graph và kiểm tra job trace:

1. **validate_contract** xác nhận commit SHA và pipeline ID có giá trị.
2. **package_release** tạo **dist/release.txt** và **dist/release.sha256**.
3. **test_contract** tải artifact, chạy **sha256sum -c** và hoàn tất thành công.
4. **deploy_staging** triển khai đúng manifest đã tạo ở bước package.
5. **verify_staging** chạy smoke test và xác nhận ứng dụng sẵn sàng.
6. **rollback_staging** không chạy vì pipeline không có job thất bại.

Kiểm tra nội dung manifest và checksum trong job trace hoặc artifact đã tải xuống. Đối chiếu commit SHA và pipeline ID với pipeline đang xem. Nếu dùng container image, so sánh digest được build, digest được lưu trong release metadata và digest thực tế đang chạy trong staging.

Hợp đồng thành công đạt yêu cầu khi tất cả job bắt buộc đều xanh, artifact có thể truy vết về commit, môi trường chạy đúng artifact và smoke test thành công.

## 5. Mô phỏng lỗi ở từng giai đoạn

Mở **Build > Pipelines > Run pipeline** trong branch thực hành và đặt biến **FAILURE_POINT** theo từng tình huống. Mỗi lần chạy là một pipeline mới, do đó có thể so sánh rõ trạng thái và side effect giữa các lần chạy.

| Giá trị **FAILURE_POINT** | Điểm lỗi | Kết quả cần quan sát |
| --- | --- | --- |
| **validate** | Kiểm tra đầu vào | Pipeline dừng ở validate; package và deploy không chạy |
| **test** | Kiểm tra artifact | Package thành công, test thất bại; deploy bị bỏ qua |
| **deploy** | Sau khi script deploy cập nhật staging | Deploy job thất bại; rollback kiểm tra release history và khôi phục phiên bản trước |
| **verify** | Sau smoke test | Verify thất bại; rollback khôi phục phiên bản trước và chạy smoke test lại |
| **cancel** | Job chờ trong test stage | Pipeline bị hủy; deploy không được bắt đầu |
| **none** | Không mô phỏng lỗi | Toàn bộ luồng thành công |

**Lỗi validate:** đặt **FAILURE_POINT=validate**. Xác nhận job đỏ và các stage sau không chạy. Rollback nếu được gọi phải xác định pipeline chưa triển khai gì và không thay đổi staging.

**Lỗi test:** đặt **FAILURE_POINT=test**. Xác nhận artifact đã được tạo nhưng deploy không chạy vì job phụ thuộc bắt buộc thất bại. Đây là điều kiện quan trọng: một package tồn tại không đồng nghĩa package đó được phép phát hành.

**Lỗi deploy:** đặt **FAILURE_POINT=deploy**. Script deploy chạy trước rồi job mới trả exit code khác 0. Trong môi trường thử nghiệm, điều này mô phỏng trường hợp thao tác đã thay đổi trạng thái nhưng bước điều khiển phát hiện lỗi. Rollback phải xác định deployment của pipeline hiện tại đã được áp dụng và khôi phục bản trước đó.

**Lỗi verify:** đặt **FAILURE_POINT=verify**. Triển khai và smoke test ban đầu chạy, sau đó job trả lỗi mô phỏng. Rollback phải chạy, đưa staging về phiên bản ổn định trước và xác minh lại. Nếu rollback không thành công, pipeline phải giữ trạng thái thất bại và log cần chỉ rõ bước khôi phục nào gặp lỗi.

Không dùng lỗi mô phỏng để kết luận script triển khai thật có thể rollback an toàn. Cần kiểm tra riêng khả năng phục hồi của nền tảng đích, bao gồm migration dữ liệu, thay đổi schema, cấu hình ngoài ứng dụng và side effect đã phát sinh.

## 6. Mô phỏng hủy pipeline

Đặt **FAILURE_POINT=cancel** rồi chạy pipeline. **cancel_probe** xuất hiện trong test stage và chờ 300 giây. Trong lúc job đang chạy, mở trang pipeline và chọn **Cancel pipeline**.

Kiểm tra các điểm sau:

- Pipeline chuyển sang trạng thái canceled; **cancel_probe** không được tính là thành công.
- Job deploy ở stage tiếp theo không bắt đầu.
- Không có deployment mới được ghi nhận trong staging.
- Các job bị hủy không được hiểu là đã hoàn tất công việc hoặc đã tự dọn sạch mọi tài nguyên bên ngoài.

**interruptible: true** cho phép GitLab hủy job khi áp dụng cơ chế auto-cancel pipeline phù hợp. **interruptible: false** trên deploy giúp job không bị auto-cancel chỉ vì có commit mới theo chính sách đó. Thuộc tính này không ngăn người có quyền chủ động bấm hủy pipeline; nó cũng không biến deploy thành giao dịch có thể tự rollback.

Hủy pipeline khi deploy đang chạy có thể để lại trạng thái dở dang tùy nền tảng triển khai và thời điểm tín hiệu dừng được xử lý. Nếu việc hủy xảy ra sau khi môi trường đã thay đổi, hãy đọc trạng thái thực tế của release rồi chạy quy trình rollback độc lập. Pipeline canceled không tự kích hoạt job **when: on_failure**, vì canceled và failed là hai trạng thái khác nhau.

Các tác vụ cleanup nên idempotent và có cơ chế hết hạn cho tài nguyên tạm thời. Không phụ thuộc hoàn toàn vào **after_script** hoặc shell trap để xóa tài nguyên từ xa: tiến trình có thể bị dừng đột ngột, Runner mất kết nối hoặc job hết thời gian. Với môi trường ephemeral, hãy gắn owner/TTL vào tài nguyên và có tác vụ dọn dẹp độc lập.

## 7. Kiểm chứng retry và tính idempotent

Retry là tạo một lần thực thi mới cho job đã thất bại. Nó không khôi phục trạng thái bên ngoài và không xóa side effect của lần chạy trước. Nếu một job đã upload package, tạo release hoặc cập nhật môi trường rồi mới thất bại, lần retry có thể thực hiện lại thao tác đó.

Trong ví dụ, **test_contract** có cấu hình:

~~~yaml
retry:
  max: 1
  when: runner_system_failure
~~~

Cấu hình này chỉ yêu cầu GitLab thử lại tối đa một lần khi job gặp lỗi hệ thống của Runner. Một lỗi kiểm thử được script chủ động trả về, như **FAILURE_POINT=test**, là lỗi logic của job và không khớp điều kiện retry này. Đây là chủ ý: không nên tự động lặp lại một assertion sai hoặc một lỗi cấu hình cố định.

Để kiểm chứng retry:

1. Dùng một Runner thử nghiệm có thể quan sát lỗi hệ thống hoặc chờ một sự cố Runner tạm thời đã được phê duyệt trong môi trường test.
2. Xác nhận job thất bại với loại lỗi Runner được cấu hình trong **retry**.
3. Quan sát GitLab tạo lần thực thi lại và ghi nhận attempt trong job history.
4. Xác nhận lần chạy lại vẫn dùng cùng commit và cùng định danh artifact của pipeline.
5. Kiểm tra không có package, release hoặc deployment bị tạo trùng.

Nếu không thể chủ động tạo lỗi Runner an toàn, hãy kiểm chứng retry thủ công: chạy job khi một dependency thử nghiệm tạm thời không sẵn sàng, khôi phục dependency rồi chọn **Retry** cho job. Phân biệt rõ retry thủ công với cơ chế **retry** tự động trong YAML. Không dùng lỗi giả lập **script_failure** để chứng minh **runner_system_failure** hoạt động.

Các thao tác có side effect cần thiết kế idempotent. Một số biện pháp thường dùng:

- Dùng commit SHA và pipeline ID làm khóa truy vết; với thao tác tạo release, bổ sung khóa idempotency theo ứng dụng hoặc nền tảng đích.
- Publish artifact một lần rồi promote cùng artifact qua các môi trường; không build lại trong job deploy hoặc rollback.
- Dùng image digest hoặc checksum thay cho tag có thể bị ghi đè.
- Khi cập nhật môi trường, so sánh trạng thái mong muốn với trạng thái hiện tại trước khi thay đổi.
- Tuần tự hóa thao tác cùng môi trường bằng **resource_group**.
- Lưu kết quả thao tác và deployment history ở hệ thống bền vững, không chỉ trong filesystem của job.

Chỉ thêm retry cho lỗi được xác định là tạm thời, ví dụ lỗi Runner hoặc một số lỗi kết nối có thể phục hồi. Retry quá rộng có thể kéo dài thời gian phản hồi, che khuất lỗi thật và lặp lại side effect. Với lỗi script hoặc kiểm thử, hãy sửa nguyên nhân rồi chạy pipeline mới hoặc retry có chủ đích sau khi đã xác nhận đầu vào.

## 8. Thiết kế và kiểm tra rollback

Rollback là một thao tác triển khai có kiểm soát để đưa môi trường về bản phát hành ổn định trước đó. Nó phải xác định chính xác phiên bản đích, có quyền phù hợp, được tuần tự hóa với các thao tác deploy khác và kiểm tra kết quả sau khi hoàn tất.

Trong pipeline mẫu, **rollback_staging** dùng **when: on_failure**. Script **ci/rollback.sh** cần thực hiện các bước:

1. Đọc deployment history của môi trường staging.
2. Xác nhận pipeline hiện tại có tạo hoặc thay đổi deployment đang hoạt động. Nếu chưa có thay đổi, ghi log no-op và kết thúc thành công.
3. Lấy digest hoặc artifact reference của bản ổn định ngay trước deployment hiện tại.
4. Triển khai lại đúng artifact cũ; không build lại source branch cũ.
5. Chờ rollout hoàn tất, sau đó gọi smoke test.
6. Ghi lại kết quả rollback, phiên bản trước/sau và pipeline ID để truy vết.

Điều kiện **--only-if-pipeline** trong ví dụ thể hiện một guard cần có trong script: chỉ rollback khi trạng thái hiện tại do pipeline thất bại này tạo ra. Điều này ngăn một lỗi ở validate hoặc test làm rollback nhầm một deployment hợp lệ đã tồn tại từ trước.

**resource_group: staging** ở cả deploy và rollback giúp hai thao tác không chạy đồng thời trên cùng môi trường. Nếu nhiều pipeline đang chờ, cần xem xét thứ tự phát hành và kiểm tra release hiện tại ngay trước khi rollback. Không được khôi phục một phiên bản cũ hơn nếu một pipeline mới hơn đã triển khai và xác minh thành công sau đó.

Rollback ứng dụng không phải lúc nào cũng đảo ngược được thay đổi dữ liệu. Migration database có thể không tương thích ngược; thao tác gửi email, thanh toán hoặc gọi API bên ngoài có thể không thể thu hồi. Với thay đổi có dữ liệu, cần kế hoạch expand/contract, backup, migration đảo ngược hoặc forward fix phù hợp. Hãy thử diễn tập trên staging với dữ liệu đại diện trước khi áp dụng quy trình production.

Nếu rollback thất bại, không đánh dấu pipeline là đã phục hồi. Giữ lại log và release metadata, thông báo trạng thái môi trường chưa được xác minh, sau đó dùng quy trình sự cố của nhóm để xử lý thủ công.

## 9. Bảng đối chiếu trạng thái và hành vi mong đợi

| Tình huống | Trạng thái pipeline/job | Deploy có được chạy? | Rollback |
| --- | --- | --- | --- |
| Luồng bình thường | Các job bắt buộc thành công | Có | Không chạy |
| Validate thất bại | Pipeline failed tại validate | Không | Guard xác nhận không có thay đổi, no-op |
| Test thất bại | Pipeline failed tại test | Không | Guard xác nhận không có thay đổi, no-op |
| Deploy lỗi sau khi cập nhật môi trường | Pipeline failed tại deploy | Đã bắt đầu | Khôi phục bản trước nếu release của pipeline hiện tại đang hoạt động |
| Verify thất bại | Pipeline failed tại verify | Đã hoàn tất bước deploy | Khôi phục bản trước và kiểm tra lại |
| Hủy trong test stage | Pipeline canceled | Không | Không tự chạy; kiểm tra trạng thái thực tế nếu cần |
| Hủy trong lúc deploy | Pipeline canceled hoặc job canceled | Có thể đã thay đổi một phần | Điều tra trạng thái thực tế, dùng rollback độc lập nếu cần |
| Runner system failure ở job có retry | Job có thể được chạy lại tối đa một lần | Chỉ khi các dependency bắt buộc cuối cùng thành công | Không tự rollback chỉ vì retry |
| Rollback thất bại | Pipeline vẫn failed | Không được coi là đã phục hồi | Cần xử lý sự cố và xác minh thủ công |

## 10. Các lỗi thiết kế thường gặp

**Retry mọi lỗi:** đặt **retry: 2** mà không giới hạn loại lỗi khiến lỗi logic bị lặp lại và làm pipeline chậm. Chọn loại lỗi tạm thời cụ thể, theo dõi số attempt và giữ nguyên dấu vết lần chạy trước.

**Triển khai từ tag mutable:** dùng **latest** hoặc tag có thể ghi đè khiến rollback không chắc đang khôi phục đúng byte artifact. Lưu digest bất biến trong release metadata và triển khai bằng digest đó.

**Build lại khi rollback:** build source cũ lần nữa có thể tạo artifact khác vì dependency, base image hoặc toolchain đã thay đổi. Promote lại artifact cũ đã được kiểm chứng.

**Coi hủy là rollback:** GitLab dừng job nhưng không thể tự đảo ngược mọi thay đổi đã gửi đến hệ thống bên ngoài. Kiểm tra trạng thái thật và có quy trình phục hồi độc lập.

**Rollback không có guard:** một test thất bại trước deploy không được phép khiến hệ thống quay lui release đang chạy hợp lệ. Script phải kiểm tra pipeline nào tạo ra deployment hiện tại.

**Hai pipeline deploy cùng lúc:** các job có thể xen kẽ thao tác, khiến bản cũ ghi đè bản mới. Dùng **resource_group**, kiểm tra thứ tự release và từ chối triển khai một revision cũ hơn nếu chính sách không cho phép.

**Chỉ kiểm tra job exit code:** deploy script trả về 0 không chứng minh ứng dụng đang phục vụ đúng phiên bản. Kiểm tra endpoint, trạng thái rollout và version/digest thực tế.

**Để lộ biến mô phỏng:** biến điều khiển lỗi có thể bị lạm dụng nếu xuất hiện trong pipeline production hoặc pipeline từ nguồn không tin cậy. Giới hạn branch, environment và quyền đặt pipeline variables; xóa cơ chế mô phỏng sau bài thực hành nếu không còn cần thiết.

## 11. Tiêu chí hoàn thành bài thực hành

Đánh dấu hoàn thành khi đã thu thập được bằng chứng cho từng điều kiện sau:

- [ ] Pipeline chạy bình thường từ validate đến verify và có thể truy vết artifact về commit SHA cùng pipeline ID.
- [ ] Lỗi validate và test làm pipeline thất bại, không cho phép deploy chạy.
- [ ] Lỗi deploy sau khi môi trường đã thay đổi kích hoạt rollback có guard.
- [ ] Lỗi verify khiến hệ thống khôi phục artifact ổn định trước đó và smoke test lại thành công.
- [ ] Hủy trong test stage tạo trạng thái canceled và không bắt đầu deploy.
- [ ] Đã quan sát retry tự động cho loại lỗi Runner được cấu hình hoặc retry thủ công sau khi phục hồi dependency tạm thời.
- [ ] Retry không tạo artifact hoặc deployment trùng; các thao tác có side effect có tính idempotent.
- [ ] Rollback không làm thay đổi môi trường khi pipeline thất bại trước deploy.
- [ ] **resource_group** ngăn deploy và rollback chạy đồng thời trên cùng staging.
- [ ] Log và deployment history đủ thông tin để xác định commit, artifact digest, pipeline ID và kết quả cuối cùng.

Lưu lại pipeline URL, job trace của các tình huống, artifact manifest, checksum và deployment history. Khi báo cáo, ghi rõ tình huống đã mô phỏng, trạng thái GitLab quan sát được, trạng thái môi trường sau cùng và bằng chứng xác minh. Không ghi nhận rollback thành công chỉ dựa trên việc job rollback xanh; cần xác nhận phiên bản thực tế đang chạy.

Sau bài thực hành, nhóm có thể dùng cùng hợp đồng để thiết kế kiểm thử pipeline cho merge request, phát hành định kỳ và triển khai production. Các điểm cần giữ nhất quán là artifact bất biến, điều kiện deploy rõ ràng, retry có chọn lọc, trạng thái hủy minh bạch và rollback có thể truy vết.
