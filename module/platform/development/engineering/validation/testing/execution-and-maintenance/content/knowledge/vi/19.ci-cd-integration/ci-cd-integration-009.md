# Xử lý job cũ khi có commit mới mà vẫn giữ bằng chứng cần thiết

Trong CI/CD, một nhánh có thể nhận commit mới trong khi job của commit trước vẫn đang chạy. Kết quả của job cũ có thể không còn đại diện cho trạng thái mới nhất của nhánh, nhưng log, test report, failure và trạng thái dependency của nó vẫn có giá trị điều tra. Nếu hủy job mà không giữ bằng chứng, nhóm mất dữ liệu về thời điểm lỗi xảy ra. Nếu để mọi job cũ chạy tới cùng, pipeline tiêu tốn tài nguyên và có thể tiếp tục tác động lên môi trường dùng chung.

Cách vận hành phù hợp là xác định rõ khi nào một job bị commit mới thay thế, dừng job theo quy trình có kiểm soát và lưu bằng chứng theo định danh bất biến của commit/run/attempt. Trạng thái của job cũ cần thể hiện nó đã bị supersede; kết quả của job mới được gắn với commit mới. Không ghi đè report cũ bằng kết quả mới và không để một job cũ hoàn tất muộn rồi cập nhật nhầm trạng thái của HEAD hiện tại.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, xử lý job cũ là một phần của vận hành CI/CD đáng tin cậy. Bài học này trình bày chính sách supersession, cancellation, thu thập artifact, cleanup tài nguyên và cách bảo đảm bằng chứng vẫn truy vết được sau khi có commit mới.

## 1. Vì sao commit mới có thể làm job cũ lỗi thời?

Một pipeline thường được kích hoạt bởi push, pull request update, merge queue hoặc lịch chạy. Khi một commit mới xuất hiện trên cùng nhánh hoặc pull request, pipeline trước đó có thể đang build, chạy test tích hợp hoặc triển khai preview.

Ví dụ:

1. Commit A được push và tạo pipeline A.
2. Pipeline A bắt đầu integration test và cấp database/container riêng.
3. Người phát triển push commit B lên cùng pull request.
4. Pipeline B được tạo với mã nguồn mới.
5. Pipeline A tiếp tục chạy dù kết quả của nó không còn là tín hiệu mới nhất cho pull request.

Pipeline A có thể tiêu tốn runner, giữ lock, tạo message hoặc cập nhật môi trường. Tuy nhiên, log và failure của A vẫn phản ánh trạng thái mã nguồn tại commit A. Nếu hủy A, cần giữ lại những gì đã thu thập được và ghi rõ lý do hủy.

## 2. Phân biệt superseded, failed, cancelled và completed

Không nên gộp mọi job dừng trước khi hoàn tất thành một trạng thái chung. Các trạng thái sau có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Completed | Job hoàn tất bình thường | Có kết quả đầy đủ theo workflow |
| Failed | Job kết thúc với lỗi | Failure cần được phân tích |
| Cancelled manually | Người dùng hoặc operator chủ động hủy | Cần ghi actor và lý do |
| Cancelled by timeout | Hết deadline | Cần ghi timeout phase |
| Superseded by newer commit | Commit mới thay thế job cũ trong cùng phạm vi | Kết quả cũ vẫn thuộc commit cũ |
| Runner lost | Runner mất liên lạc hoặc bị dừng đột ngột | Outcome có thể chưa xác định |
| Skipped | Điều kiện workflow không cho job chạy | Không có attempt thực thi |

Một job bị supersede không nhất thiết là test failure. Nó có thể bị hủy vì đã có commit mới hơn. Tuy vậy, nếu job đã phát hiện lỗi trước khi bị hủy, failure đó vẫn cần được lưu cùng artifact và trạng thái superseded.

Không đổi một test failure thành superseded chỉ vì commit mới xuất hiện sau khi test đã thất bại. Ghi lại cả kết quả attempt và sự kiện supersession theo thời gian.

## 3. Xác định phạm vi job nào được phép thay thế

Không phải mọi commit mới đều nên hủy mọi job cũ. Chính sách cần xác định một supersession group, thường dựa trên:

- Repository và workflow/pipeline.
- Pull request number hoặc branch/ref.
- Loại job, ví dụ unit test, integration test, preview build.
- Environment hoặc resource pool mà job sử dụng.
- Mục tiêu của job: kiểm tra nhanh, phát hành, migration hoặc deploy.

Một commit mới trên pull request 42 có thể thay thế pipeline kiểm tra pull request 42. Nó không nên hủy job phát hành của tag release hoặc job thuộc pull request khác chỉ vì cùng repository.

Cần phân biệt branch ref với commit SHA. Branch ref là tên di động trỏ tới commit hiện tại; SHA là định danh bất biến của nội dung đã được kiểm tra. Mỗi job cần ghi SHA thực tế được checkout và chạy.

## 4. Pin job vào commit SHA

Job phải chạy trên đúng commit đã kích hoạt nó. Không để bước checkout hoặc script sau đó tự lấy branch HEAD mới nhất, vì job A có thể vô tình chạy code của B nhưng vẫn được ghi nhận là kết quả của A.

Một workflow nên:

1. Ghi event payload và commit SHA đã kích hoạt run.
2. Checkout đúng SHA đó.
3. Ghi SHA thực tế từ repository vào run metadata.
4. Gắn SHA vào test report, log và artifact manifest.
5. Dùng SHA làm một phần của artifact identity.
6. Trước khi publish kết quả cho branch/PR, kiểm tra commit đó còn là revision được yêu cầu hay không.

Ví dụ GitHub Actions:

~~~yaml
steps:
  - name: Checkout triggering commit
    uses: actions/checkout@v4
    with:
      ref: ${{ github.sha }}

  - name: Record source revision
    shell: bash
    run: |
      mkdir -p artifacts
      git rev-parse HEAD > artifacts/commit-sha.txt
      printf 'event_sha=%s\n' "$GITHUB_SHA" \
        >> artifacts/run-metadata.txt
~~~

Đây là ví dụ cho GitHub Actions. Với nền tảng khác, dùng commit SHA từ event/pipeline metadata tương ứng. Nếu workflow checkout merge commit của pull request thay vì head commit, cần ghi rõ loại revision đó trong metadata.

## 5. Chọn chính sách cancellation phù hợp

Có ba chiến lược chính:

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Cancel immediately | Hủy job cũ ngay khi nhận commit mới | Job ngắn, không có side effect hoặc artifact quan trọng |
| Graceful cancellation | Ngừng bước mới, thu diagnostics, cleanup rồi dừng | Integration test, browser test, job tạo tài nguyên |
| Let finish | Cho job cũ chạy hết nhưng đánh dấu không còn là latest | Job gần hoàn tất, kết quả cần lưu hoặc có chi phí hủy cao |

Có thể kết hợp theo loại job. Lint và unit test nhanh thường có thể hủy sớm. Integration test cần thu log và cleanup. Migration, deploy hoặc thao tác có side effect không nên bị hủy giữa chừng nếu hệ thống không hỗ trợ rollback hoặc resume an toàn.

Chính sách cần cân bằng ba yếu tố: độ mới của kết quả, chi phí runner và giá trị bằng chứng. Không bật cancel-in-progress cho toàn bộ workflow mà chưa đánh giá từng job.

## 6. Quy trình graceful cancellation

Một job cũ có thể thực hiện quy trình dừng theo các bước:

1. Nhận tín hiệu superseded và ghi sự kiện với commit mới thay thế.
2. Ngừng nhận test case hoặc task mới.
3. Cho phép bước đang chạy dừng tại checkpoint an toàn.
4. Thu thập test report, log, process state và dependency diagnostics.
5. Flush log collector và upload artifact đã tạo.
6. Cleanup resource thuộc job cũ.
7. Ghi cleanup summary và resource còn sót.
8. Đóng process/worker và đánh dấu job superseded.

Không phải job nào cũng có thể hoàn thành toàn bộ các bước. Nếu runner bị kill hoặc mất mạng, artifact cuối có thể chưa upload được. Vì vậy, cần stream log và lưu bằng chứng định kỳ trong suốt job, thay vì chỉ thu thập ở bước cuối.

## 7. Phân biệt cancellation request với cancellation hoàn tất

Gửi tín hiệu cancel không có nghĩa process và side effect đã dừng. Có thể có nhiều tầng:

- CI server đánh dấu run cancelled.
- Runner nhận tín hiệu dừng.
- Shell hoặc test process nhận SIGINT/SIGTERM.
- Child process hoặc container vẫn còn hoạt động.
- Request đã gửi tới API tiếp tục được server xử lý.
- Worker bất đồng bộ tiếp tục tiêu thụ message.
- Cloud resource vẫn tồn tại sau khi runner biến mất.

Cần ghi các mốc: cancel_requested_at, cancel_acknowledged_at, process_stopped_at, cleanup_completed_at và final_status. Nếu không xác nhận được process đã dừng, đánh dấu outcome là incomplete/lost và giữ resource ID để phục hồi.

Không coi trạng thái cancelled trên giao diện CI là bằng chứng rằng mọi process hoặc tài nguyên bên ngoài đã được giải phóng.

## 8. Bảo toàn log liên tục trong lúc job chạy

Log được ghi liên tục sẽ tồn tại ngay cả khi runner bị dừng bất ngờ. Các nguồn nên được stream hoặc flush theo chu kỳ:

- Test runner stdout/stderr.
- Application log.
- Container log.
- Browser console và network summary.
- Database/broker diagnostics cần thiết.
- CI step log và worker lifecycle events.
- Resource usage và health state.

Dùng log collector hoặc file rotation có giới hạn dung lượng. Mỗi dòng log nên có timestamp và metadata run/commit/worker nếu có thể. Không buffer toàn bộ log trong memory để chỉ ghi ra khi job kết thúc.

Với log có thể chứa secret, hãy redact trước khi gửi tới nơi lưu trữ. Không bật debug wire logging toàn phần trên môi trường có dữ liệu nhạy cảm nếu chưa xác minh cơ chế masking.

## 9. Artifact phải có định danh bất biến

Không lưu artifact chỉ dưới tên branch hoặc đường dẫn latest. Branch có thể trỏ sang commit mới và lần upload sau có thể ghi đè bằng chứng cũ.

Một artifact identity nên chứa:

- Repository/project ID.
- Workflow/pipeline name và run ID.
- Commit SHA.
- Pull request hoặc branch/ref.
- Job name và matrix dimensions nếu có.
- Attempt number.
- Artifact type và creation time.

Ví dụ:

~~~text
ci-evidence/
  repository-A/
    pull-42/
      commit-8f31a2c/
        run-18420/
          integration-linux/
            attempt-1/
              run-metadata.json
              test-report.xml
              application.log
              dependency-state.json
              cleanup-summary.json
              artifact-manifest.json
~~~

Nếu cùng commit được chạy lại, run ID và attempt vẫn phân biệt được các lần thực thi. Không gộp artifact của hai run chỉ vì SHA giống nhau.

## 10. Manifest liên kết bằng chứng

Mỗi job nên tạo manifest liệt kê artifact, nguồn, thời gian, checksum nếu cần và trạng thái upload.

Ví dụ:

~~~json
{
  "repository": "repository-A",
  "ref": "refs/pull/42/merge",
  "commit_sha": "8f31a2c",
  "run_id": "18420",
  "job": "integration-linux",
  "attempt": 1,
  "status": "SUPERSEDED",
  "superseded_by": "b72c9e1",
  "cancel_reason": "NEWER_COMMIT",
  "artifacts": [
    {
      "name": "test-report.xml",
      "path": "integration/test-report.xml",
      "captured": true,
      "uploaded": true
    },
    {
      "name": "application.log",
      "path": "logs/application.log",
      "captured": true,
      "uploaded": true
    }
  ]
}
~~~

Manifest giúp người điều tra biết artifact nào có thật, artifact nào chưa thu thập hoặc upload thất bại. Không ghi đường dẫn giả hoặc đánh dấu uploaded trước khi storage xác nhận.

Nếu artifact được lưu ở nhiều nơi, manifest có thể tham chiếu object key hoặc artifact ID. Tránh lưu URL có credential tạm thời; dùng ID hoặc đường dẫn nội bộ có kiểm soát quyền.

Cơ chế concurrency của CI thường biết run nào bị hủy nhưng không nhất thiết cung cấp SHA của commit thay thế cho process cũ. Nếu cần trường superseded_by chính xác, event handler hoặc controller phải lưu quan hệ giữa old run ID và SHA mới trước hoặc cùng lúc gửi lệnh cancel. Nếu không có nguồn xác nhận, ghi superseding_sha là unknown và liên kết sau từ event history; không suy ra bằng cách đọc branch HEAD vì nhánh có thể đã nhận thêm commit khác.

## 11. Lưu trạng thái test và cancellation riêng biệt

Một job có thể có test result một phần rồi bị supersede. Cần lưu kết quả từng test đã chạy và trạng thái job tổng hợp riêng.

Ví dụ:

| Test | Attempt result | Job kết thúc |
|---|---|---|
| TC-LOGIN-001 | Passed | Đã hoàn tất |
| TC-ORDER-014 | Failed | Failure đã được ghi |
| TC-PAYMENT-006 | Not started | Chưa chạy |
| TC-ASYNC-021 | Running khi cancel | Interrupted |
| Job tổng thể | Superseded | Commit mới thay thế |

Không chuyển test chưa chạy thành failed. Không chuyển test đã fail thành skipped chỉ vì job bị hủy sau đó. Test đang chạy cần trạng thái interrupted/cancelled hoặc incomplete, cùng thông tin về checkpoint cuối.

Nếu framework chỉ xuất một report cuối, cần có event stream hoặc listener lưu test result khi từng test kết thúc để tránh mất kết quả đã có khi runner bị dừng.

## 12. Hủy job cũ mà không làm mất kết quả mới

Commit SHA cần là khóa của kết quả kiểm tra. Kết quả của commit A chỉ được gắn vào A. Khi commit B xuất hiện, CI có thể đánh dấu A là superseded đối với trạng thái hiện tại của branch/PR, nhưng không sửa nội dung lịch sử của A.

Trước khi cập nhật status tổng hợp:

1. Đọc SHA mà pipeline được tạo cho.
2. Đọc SHA hiện tại của branch/PR hoặc event mới nhất.
3. Nếu SHA khác, không publish A như kết quả mới nhất.
4. Giữ check/run record của A gắn với SHA A.
5. Ghi superseded_by = SHA B.
6. Để pipeline B tạo kết quả riêng cho SHA B.

Nếu hai job hoàn tất gần như cùng lúc, cần compare-and-set hoặc kiểm tra revision trước khi cập nhật một pointer kiểu latest. Không dùng một biến mutable duy nhất mà mọi job đều có thể ghi, vì job cũ có thể hoàn tất muộn và ghi đè trạng thái của job mới.

## 13. Ví dụ concurrency trong GitHub Actions

GitHub Actions hỗ trợ concurrency group để giới hạn các run/job cùng nhóm. Ví dụ dưới đây áp dụng ở cấp job để các integration job cũ trên cùng pull request hoặc ref có thể bị thay thế:

~~~yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    concurrency:
      group: integration-${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
      cancel-in-progress: true

    steps:
      - name: Checkout triggering commit
        uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - name: Run integration tests
        run: ./mvnw verify

      - name: Collect diagnostics
        if: ${{ always() }}
        run: ./scripts/collect-test-diagnostics.sh

      - name: Upload attempt evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: integration-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
          path: artifacts/
          if-no-files-found: warn
          retention-days: 14
~~~

Ví dụ cần được điều chỉnh theo workflow thực tế. Group phải phân biệt workflow và phạm vi branch/PR; nếu group quá rộng, một job không liên quan có thể hủy nhầm job khác. Không dùng chính sách này cho deploy/release job có side effect không thể hủy an toàn.

Concurrency group chỉ điều phối run pending/running. Các trường status=SUPERSEDED, superseded_by và cancel_reason trong manifest minh họa cần được điền bởi event handler/controller hoặc bước điều phối có quyền đọc sự kiện commit mới; chúng không tự xuất hiện trong context của job cũ chỉ nhờ cancel-in-progress.

Điều kiện always() yêu cầu bước thu thập/upload được thử chạy sau các kết quả trước đó, nhưng không bảo đảm artifact luôn được upload khi runner bị kill, mất mạng hoặc nền tảng chấm dứt job ngay lập tức. Hãy kiểm tra hành vi cancellation trên CI đang dùng và duy trì log streaming/remote evidence để giảm mất mát.

## 14. Khi nào không nên bật cancel-in-progress?

Một số job cần hoàn tất hoặc có quy trình dừng riêng:

- Deploy đang chuyển traffic hoặc cập nhật nhiều resource.
- Database migration đã bắt đầu transaction hoặc thay đổi schema.
- Job tạo package/signature cần được lưu để audit.
- Test chạy trên thiết bị hoặc phần cứng độc quyền, cần dừng theo lệnh chuyên biệt.
- Job có side effect bên ngoài không thể rollback.
- Job phục vụ release/tag hoặc compliance evidence.
- Job đã gần hoàn tất và chi phí chạy lại lớn hơn thời gian chờ.

Với các trường hợp này, có thể để job cũ hoàn tất nhưng đánh dấu kết quả không còn là latest, hoặc yêu cầu checkpoint/compensation trước khi dừng. Quyết định cần dựa trên tính an toàn của thao tác và giá trị của bằng chứng.

Không mặc định rằng mọi commit mới đều ưu tiên hơn một release pipeline đang chạy. Scope và priority phải được định nghĩa theo loại workflow.

## 15. Giữ bằng chứng khi job bị hủy giữa chừng

Artifact cuối cùng có thể chưa tồn tại nếu job bị hủy giữa test. Có thể giảm mất mát bằng các cách:

- Ghi log vào file và flush theo chu kỳ.
- Upload report trung gian sau từng test suite hoặc shard.
- Stream log tới collector bên ngoài runner.
- Tạo checkpoint metadata khi hoàn thành từng phase.
- Ghi resource ID ngay sau khi cấp phát.
- Dùng sidecar/agent thu thập log độc lập với test process nếu nền tảng hỗ trợ.
- Tạo manifest cập nhật dần và hoàn tất khi job dừng.

Mỗi checkpoint nên ghi captured_at và phase. Nếu artifact chỉ có một phần, manifest phải thể hiện partial=true hoặc capture_status=INCOMPLETE. Không trình bày artifact một phần như report hoàn chỉnh.

Với test suite lớn, chia theo shard hoặc suite để mỗi phần có artifact độc lập. Khi job bị hủy, những shard đã hoàn tất vẫn có thể giữ bằng chứng.

## 16. Job finalizer và bước always-run

Một workflow có thể có bước finalizer để thu thập artifact, ghi trạng thái và cleanup sau khi test kết thúc. Bước này nên:

1. Chạy sau các bước test theo điều kiện phù hợp với nền tảng.
2. Thu thập report và log đã tồn tại.
3. Chụp trạng thái dependency trước teardown.
4. Ghi cancellation reason và superseding SHA.
5. Cleanup tài nguyên thuộc run.
6. Upload artifact và manifest.
7. Đánh dấu finalizer status riêng.

Không nên đặt cleanup trước diagnostics nếu cleanup xóa container, queue hoặc database cần điều tra. Không để lỗi của finalizer ghi đè test failure hoặc cancellation reason ban đầu; lưu chúng thành các kết quả riêng.

Nếu nền tảng hủy toàn bộ job ngay lập tức, finalizer trong cùng job có thể không chạy. Khi đó dùng collector bên ngoài, artifact streaming hoặc job phục hồi độc lập dựa trên run metadata.

## 17. Cleanup tài nguyên thuộc job cũ

Job cũ có thể để lại container, namespace database, queue, subscription, cloud resource, file hoặc lock. Mỗi resource cần label/metadata gồm run ID, commit SHA và owner.

Cleanup chỉ được xóa resource do job cũ sở hữu. Không dùng tên project hoặc prefix chung của branch nếu job mới đang sử dụng cùng môi trường.

Quy trình:

- Ngừng tạo resource mới.
- Chờ task đang hoạt động dừng hoặc đạt checkpoint.
- Thu thập diagnostics.
- Đóng consumer, connection và subscription của run.
- Xóa resource theo ID hoặc namespace của run.
- Xác minh trạng thái đã xóa.
- Ghi resource còn sót và lỗi cleanup.
- Đặt TTL hoặc giao janitor xử lý nếu runner không thể hoàn tất.

Với Docker Compose, dùng project name riêng theo run ID. Với database, dùng schema/tenant riêng. Với cache, dùng prefix riêng. Với cloud resource, gắn tag owner và expiration. Không cleanup bằng lệnh reset toàn cục trên môi trường dùng chung.

## 18. Không để job cũ ghi đè môi trường của commit mới

Hai job có thể chạy chồng lấn trong thời gian cancellation đang diễn ra. Nếu cùng deploy preview lên một URL hoặc ghi cùng database, job cũ có thể cập nhật sau job mới.

Các biện pháp:

- Tạo preview environment riêng theo PR hoặc commit.
- Dùng resource namespace theo run.
- Gắn generation/version vào update.
- Kiểm tra current SHA trước thao tác publish.
- Dùng lease hoặc fencing token nếu resource được chia sẻ.
- Chỉ cho một job owner cập nhật pointer latest.
- Cleanup theo resource ID, không theo tên chung.

Nếu preview URL cần ổn định theo pull request, dùng một controller có kiểm soát version. Controller chỉ chấp nhận cập nhật từ revision hiện tại; job cũ hoàn tất muộn sẽ bị từ chối khi generation không còn khớp.

## 19. Bảo toàn kết quả test đã hoàn tất trước cancellation

Test report có thể được ghi theo từng test hoặc suite. Khi cancellation xảy ra:

- Giữ kết quả pass/fail của test đã hoàn tất.
- Đánh dấu test đang chạy là interrupted hoặc incomplete.
- Đánh dấu test chưa bắt đầu là not started/skipped do cancellation.
- Ghi số test đã chạy, chưa chạy và đang chạy.
- Gắn từng test result với commit SHA, run ID và worker.
- Không tự động retry test interrupted nếu attempt cũ còn side effect chưa rõ.

Nếu framework chỉ ghi XML ở cuối, dùng listener hoặc reporter hỗ trợ flush kết quả theo test. Có thể tạo manifest tổng hợp từ event đã nhận. Không suy diễn test chưa xuất hiện trong report là pass.

## 20. Phân biệt bằng chứng commit cũ với bằng chứng commit mới

Khi commit B thay thế A, hai bộ bằng chứng trả lời hai câu hỏi khác nhau:

- A cho biết code tại SHA A đã được kiểm tra tới đâu trước khi bị supersede.
- B cho biết code tại SHA B có vượt qua các điều kiện CI hay không.

Không trộn log, report hoặc test result giữa hai SHA. Có thể tạo trang tổng hợp hiển thị cả hai run, nhưng mỗi artifact phải giữ source identity của nó.

Nếu B chỉ thay đổi README, nhóm vẫn có thể chọn reuse một số kết quả của A theo chính sách cache hoặc test impact analysis. Tuy nhiên, kết quả reuse phải ghi nguồn là SHA A và lý do hợp lệ; không giả làm một test mới đã chạy trên B.

## 21. Cache và kết quả có thể reuse

Cache build dependency hoặc test result có thể giúp giảm thời gian khi có commit mới. Cần phân biệt cache đầu vào với bằng chứng đầu ra:

- Dependency cache có thể reuse nếu key bao gồm lockfile/toolchain và điều kiện tương thích.
- Build cache cần key theo compiler, flags, dependency và source inputs liên quan.
- Test result cache cần xác định test nào không bị ảnh hưởng bởi thay đổi.
- Artifact failure của run cũ không phải cache để thay thế test mới.
- Kết quả được reuse phải ghi source commit và cache key.

Không dùng cache theo branch name đơn lẻ nếu branch có thể thay đổi dependency hoặc cấu hình. Dùng immutable key và fallback key có kiểm soát. Không tái sử dụng test result từ SHA cũ mà không có bằng chứng dependency graph cho thấy test không bị ảnh hưởng.

## 22. Bảo mật và retention của artifact

Log và report của job cũ có thể chứa token, cookie, dữ liệu cá nhân, endpoint nội bộ hoặc payload nhạy cảm. Việc giữ bằng chứng không có nghĩa lưu vô thời hạn hoặc mở quyền truy cập rộng.

Cần xác định:

- Artifact nào cần giữ cho điều tra và audit.
- Thời hạn retention theo loại run và loại dữ liệu.
- Redaction trước upload.
- Quyền truy cập theo repository/project/team.
- Encryption khi lưu và truyền theo chính sách nền tảng.
- Quy trình xóa artifact hết hạn.
- Manifest ghi rõ artifact đã hết hạn hay upload thất bại.

Có thể giữ lâu hơn metadata và failure summary so với raw log. Khi artifact bị xóa theo retention, giữ record về sự tồn tại, checksum/manifest nếu được phép và trạng thái expired để lịch sử không bị đứt.

## 23. Điều tra một job cũ bị supersede

Khi cần phân tích job đã bị hủy do commit mới:

1. Xác định repository, branch/PR, workflow và run ID.
2. Xác minh SHA mà job cũ đã checkout.
3. Xác định SHA mới đã supersede nó.
4. Kiểm tra thời điểm cancel request và cancellation acknowledgement.
5. Xem test nào đã hoàn tất, fail hoặc bị interrupt.
6. Mở artifact manifest và kiểm tra file captured/uploaded/partial.
7. Đối chiếu log CI, test runner và dependency.
8. Kiểm tra resource còn sót và cleanup summary.
9. Phân biệt lỗi đã xảy ra trước cancel với interruption do cancel.
10. Liên kết defect hoặc follow-up với attempt cụ thể.

Nếu artifact thiếu, ghi rõ collector nào không chạy hoặc upload thất bại. Không kết luận job không có lỗi chỉ vì report cuối không được tạo.

## 24. Kiểm tra race giữa commit mới và job hoàn tất

Một race thường gặp: job A vừa hoàn tất khi commit B được push. CI có thể nhận hai sự kiện gần như đồng thời.

Cần có quy tắc xác định latest revision bằng nguồn dữ liệu đáng tin cậy, không chỉ dựa vào thời điểm job kết thúc. Trước khi cập nhật trạng thái PR/branch hoặc deploy pointer:

- So sánh SHA của job với SHA hiện tại.
- Kiểm tra run có bị supersede/cancel hay không.
- Dùng conditional update/version nếu nhiều job có thể ghi cùng summary.
- Ghi kết quả theo SHA bất biến ngay cả khi không còn latest.
- Không cho job cũ cập nhật latest pointer sau job mới.

Thời gian kết thúc muộn hơn không có nghĩa commit cũ mới hơn. Revision identity phải quyết định quyền cập nhật trạng thái.

## 25. Kiểm thử chính sách supersession

Chính sách cancellation cần được kiểm tra như một phần của CI infrastructure. Có thể tạo workflow thử nghiệm với hai commit liên tiếp hoặc hai job cùng concurrency group.

Các kịch bản:

- Commit mới đến khi job cũ chưa bắt đầu.
- Commit mới đến khi test đang chạy.
- Commit mới đến khi artifact đang upload.
- Job cũ hoàn tất ngay trước khi commit mới đến.
- Runner mất kết nối khi đang cancellation.
- Cleanup thất bại hoặc resource còn tồn tại.
- Hai job cùng cố cập nhật latest status.
- Hai pull request khác nhau chạy cùng workflow.
- Release job và PR job chạy đồng thời.
- Job cũ có một số test fail trước khi bị supersede.

Xác minh rằng job đúng phạm vi bị hủy, job không liên quan vẫn chạy, artifact cũ không bị ghi đè, status gắn đúng SHA và tài nguyên của job cũ được cleanup hoặc ghi nhận.

## 26. Các chỉ số vận hành cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Superseded job count | Số job bị commit mới thay thế |
| Cancellation latency | Thời gian từ cancel request tới process stopped |
| Graceful cancellation rate | Tỷ lệ job hoàn tất diagnostics/cleanup trước khi dừng |
| Evidence completeness | Tỷ lệ job có đủ artifact bắt buộc |
| Artifact upload failure rate | Tỷ lệ upload thất bại hoặc thiếu file |
| Orphan resource count | Resource còn lại sau cancellation |
| Wasted runner time | Thời gian runner dùng cho job đã lỗi thời |
| Stale status update count | Số lần job cũ cố cập nhật latest result |
| Cancellation cleanup duration | Thời gian cleanup tài nguyên job cũ |

Định nghĩa mẫu số rõ. Ví dụ evidence completeness có thể tính trên job đã bắt đầu thực thi; job bị supersede trước khi runner được cấp không cần test report. Phân tích theo workflow, job type, runner pool và thời điểm trong pipeline để xác định cancellation policy có đang quá sớm hoặc quá muộn.

## 27. Những sai lầm thường gặp

**Hủy toàn bộ workflow theo branch name quá rộng:** job không liên quan bị dừng. Thiết kế concurrency group theo workflow và PR/ref cụ thể.

**Checkout branch HEAD thay vì SHA của event:** job có thể chạy code mới nhưng báo cáo cho commit cũ. Pin checkout vào revision bất biến.

**Chỉ lưu artifact ở bước cuối:** runner bị kill làm mất toàn bộ log. Stream log và upload checkpoint trong lúc chạy.

**Dùng đường dẫn artifact latest:** job mới ghi đè bằng chứng cũ. Định danh artifact bằng SHA, run ID và attempt.

**Coi cancelled là failed:** số liệu test bị sai. Ghi cancellation reason riêng và giữ test result đã quan sát.

**Coi cancelled là không có failure:** bỏ qua test đã fail trước khi bị hủy. Lưu từng test result và timestamp.

**Dùng always() như bảo đảm tuyệt đối:** runner mất hoặc bị kill vẫn có thể không upload được. Kết hợp collector độc lập và log streaming.

**Cleanup tài nguyên dùng chung:** job cũ xóa resource job mới đang dùng. Mỗi run có namespace và owner riêng.

**Job cũ cập nhật latest status muộn:** kết quả SHA cũ che kết quả SHA mới. Kiểm tra SHA và dùng conditional update.

**Hủy deploy/migration giữa side effect:** môi trường ở trạng thái nửa chừng. Thiết kế checkpoint, rollback hoặc chính sách let-finish.

**Xóa artifact cũ ngay khi có commit mới:** mất bằng chứng phục vụ defect và audit. Dùng retention theo policy.

**Không kiểm tra cancellation race:** job có thể hoàn tất ngay lúc commit mới đến. Kiểm tra revision trước khi publish.

## 28. Checklist xử lý job cũ khi có commit mới

**Khi nhận commit mới**

- [ ] Xác định repository, workflow, branch/PR và commit SHA mới.
- [ ] Tìm job cũ trong đúng supersession group.
- [ ] Kiểm tra loại job có được phép cancel hay cần let-finish.
- [ ] Ghi superseded_by và cancellation reason.
- [ ] Ngừng schedule task mới cho job cũ.
- [ ] Giữ job mới gắn với SHA mới.

**Trong cancellation**

- [ ] Gửi tín hiệu dừng có kiểm soát.
- [ ] Chờ checkpoint hoặc cancellation acknowledgement trong giới hạn.
- [ ] Thu thập test result đã hoàn tất và trạng thái test đang chạy.
- [ ] Flush log và tạo artifact manifest.
- [ ] Upload report/log/diagnostics có thể giữ được.
- [ ] Cleanup resource thuộc run cũ.
- [ ] Ghi resource còn sót nếu cleanup không hoàn tất.

**Sau cancellation**

- [ ] Đánh dấu job cũ là superseded/cancelled theo reason.
- [ ] Giữ artifact theo commit SHA/run ID/attempt.
- [ ] Xác minh không có artifact bị ghi đè.
- [ ] Xác minh job cũ không cập nhật latest status của commit mới.
- [ ] Kiểm tra resource, lock, process và subscription còn tồn tại.
- [ ] Đảm bảo pipeline mới chạy trên đúng SHA mới.

**Định kỳ**

- [ ] Theo dõi cancellation latency và wasted runner time.
- [ ] Kiểm tra evidence completeness và upload failure.
- [ ] Kiểm tra orphan resource và stale status update.
- [ ] Thử nghiệm các kịch bản cancellation race.
- [ ] Rà soát concurrency group và ngoại lệ cho release/deploy.
- [ ] Kiểm tra retention, redaction và quyền truy cập artifact.

## 29. Nguyên tắc vận hành

Xử lý job cũ khi có commit mới mà vẫn giữ bằng chứng cần thiết cần duy trì các nguyên tắc sau:

1. **Revision bất biến:** mỗi job checkout và ghi nhận đúng commit SHA đã kích hoạt nó.
2. **Supersession có phạm vi:** chỉ hủy job cũ trong cùng workflow/ref/resource group được định nghĩa.
3. **Cancellation có kiểm soát:** dừng task mới, thu diagnostics, cleanup rồi kết thúc khi có thể.
4. **Bằng chứng được ghi liên tục:** log, report và checkpoint không phụ thuộc duy nhất vào bước cuối.
5. **Artifact identity riêng:** commit SHA, run ID, job và attempt phân biệt từng bộ bằng chứng.
6. **Trạng thái không bị trộn:** superseded, failed, cancelled và runner lost có ý nghĩa riêng.
7. **Không để job cũ ghi đè:** kiểm tra revision và dùng conditional update cho latest status.
8. **Cleanup đúng owner:** chỉ xóa resource do run cũ tạo và giữ lại ID của resource còn sót.
9. **Retention có kiểm soát:** redact, phân quyền và giữ artifact theo chính sách.
10. **Xác minh cancellation:** kiểm tra process, resource và artifact sau khi job dừng.

Khi commit mới xuất hiện, pipeline cũ có thể ngừng tiêu thụ tài nguyên nhưng lịch sử của commit cũ vẫn phải nguyên vẹn. Mỗi bộ bằng chứng cần chỉ rõ revision và attempt đã tạo ra nó; kết quả của commit mới được ghi riêng. Nhờ vậy, CI/CD vừa ưu tiên trạng thái mới nhất, vừa giữ đủ dữ liệu để điều tra failure, kiểm soát cleanup và truy vết các quyết định hủy job.
