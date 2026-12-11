# Khôi phục test vào bộ bắt buộc sau khi xác minh

Một test flaky hoặc không đáng tin cậy đôi khi được tạm thời đưa ra khỏi quality gate để tránh chặn pipeline bởi những kết quả không thể phân loại. Việc quarantine giúp nhóm tiếp tục nhận tín hiệu từ các test ổn định, nhưng nó cũng làm giảm phạm vi bảo vệ. Test bị loại có thể kiểm tra luồng nghiệp vụ quan trọng; nếu để ngoài bộ bắt buộc quá lâu, regression mới có thể đi qua CI mà không bị phát hiện.

Khôi phục test vào bộ bắt buộc cần dựa trên bằng chứng rằng nguyên nhân gây mất ổn định đã được xử lý và test có thể chạy ổn định trong điều kiện đại diện. Không nên chỉ xóa nhãn quarantine sau một lần pass. Cần kiểm tra lại dữ liệu, thứ tự, mức song song, môi trường, retry, cleanup và artifact; sau đó đưa test trở lại quality gate theo một quy trình có owner, tiêu chí và khả năng theo dõi.

## 1. Quarantine là biện pháp tạm thời

Quarantine là trạng thái quản lý dành cho test chưa đủ tin cậy để tham gia gate bắt buộc. Test vẫn có thể được chạy riêng, trong nightly hoặc trong một job không chặn merge để tiếp tục thu thập dữ liệu.

Quarantine có thể phù hợp khi:

- Test có kết quả không ổn định và đang được điều tra.
- Môi trường hoặc dependency tạm thời không đáp ứng điều kiện chạy.
- Test đang được viết lại do thay đổi lớn trong sản phẩm.
- Một lỗi trong harness làm test không thể đưa ra kết quả đáng tin cậy.

Quarantine không nên trở thành trạng thái mặc định cho test khó sửa hoặc test hay thất bại. Mỗi test được quarantine cần có lý do, người chịu trách nhiệm, ngày bắt đầu, thời hạn xem xét và kế hoạch khôi phục. Nếu test kiểm tra chức năng trọng yếu, nhóm phải ghi nhận rủi ro bảo vệ bị giảm và xác định kiểm soát thay thế trong thời gian chờ.

Phân biệt rõ ba khái niệm:

- **Quarantine:** test vẫn tồn tại và có thể tiếp tục chạy ở một luồng riêng, nhưng không chặn quality gate chính.
- **Skip:** test không được thực thi trong một lần chạy hoặc theo điều kiện cấu hình.
- **Delete:** test bị loại khỏi codebase hoặc registry. Đây là quyết định thay đổi phạm vi kiểm thử, cần lý do và review riêng.

Không xóa test chỉ để làm pipeline xanh. Nếu test đã lỗi thời vì chức năng không còn tồn tại, hãy xử lý như thay đổi phạm vi kiểm thử và lưu quyết định đó; nếu test vẫn bảo vệ hành vi cần thiết, mục tiêu là sửa và khôi phục.

## 2. Vòng đời từ quarantine đến required

Một quy trình điển hình có các trạng thái:

```mermaid
flowchart TD
    A[Required test phát sinh lỗi không ổn định] --> B[Quarantine có thời hạn]
    B --> C[Điều tra và sửa nguyên nhân]
    C --> D[Chạy xác minh có kiểm soát]
    D --> E{Đủ tiêu chí ổn định?}
    E -->|Chưa| C
    E -->|Đủ| F[Candidate: chạy song song với gate]
    F --> G{Kết quả candidate đạt?}
    G -->|Không| C
    G -->|Đạt| H[Đưa lại vào bộ bắt buộc]
    H --> I[Theo dõi sau khôi phục]
    I --> J{Có tái phát?}
    J -->|Có| B
    J -->|Không| K[Tiếp tục theo dõi định kỳ]
```

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| `required` | Test là một phần của gate bắt buộc | Có tiêu chí và cấu hình gate đang áp dụng |
| `quarantined` | Test tạm thời không chặn gate chính | Có lý do, owner, ngày bắt đầu và hạn xem xét |
| `investigating` | Đang xác định nguyên nhân hoặc sửa test/sản phẩm | Có giả thuyết và bằng chứng điều tra |
| `verification` | Đang chạy chiến dịch xác minh sau sửa | Có kế hoạch seed, thứ tự, worker và môi trường |
| `candidate` | Test chạy trong pipeline nhưng chưa chặn merge | Đạt xác minh ban đầu, đang quan sát trong điều kiện CI thật |
| `restored` | Test đã trở lại gate bắt buộc | Có phê duyệt, cấu hình gate và bằng chứng liên kết |

Tên trạng thái có thể khác trong hệ thống quản lý test. Điều cần giữ là lịch sử chuyển trạng thái và bằng chứng cho từng quyết định.

## 3. Xác nhận lý do quarantine đã được xử lý

Trước khi chạy xác minh, quay lại defect hoặc ticket quarantine ban đầu. Xác định nguyên nhân đã được chứng minh hay mới chỉ có giả thuyết.

Kiểm tra các nhóm nguyên nhân thường gặp:

- **Timing:** sleep cố định, timeout quá sát, polling sai hoặc tác vụ bất đồng bộ chưa hoàn tất.
- **Order dependency:** test dùng dữ liệu, session, cấu hình hoặc global state do test khác để lại.
- **Concurrency:** nhiều worker cùng ghi dữ liệu, dùng chung port, queue, account, file hoặc connection pool.
- **Environment:** browser/runtime khác phiên bản, locale/timezone, feature flag, network, resource limit hoặc service sandbox.
- **Test design:** selector mơ hồ, assertion kiểm tra trạng thái trung gian, fixture không ổn định hoặc teardown không đầy đủ.
- **Product defect:** hành vi sản phẩm thật sự có race, timeout, mất dữ liệu hoặc phản hồi không nhất quán.

Một bản sửa đáng tin cậy cần xử lý nguyên nhân đã xác nhận. Ví dụ, nếu test fail vì hai worker sửa cùng một tài khoản, chỉ tăng timeout không giải quyết được xung đột dữ liệu. Nếu test fail vì backend cập nhật bất đồng bộ, cần chờ trạng thái nghiệp vụ hoặc sự kiện hoàn tất theo hợp đồng, không chờ một khoảng cố định tùy ý.

Nếu test bị quarantine do môi trường không sẵn sàng, xác minh health check, dependency và điều kiện triển khai trước khi đưa test trở lại. Nếu chức năng sản phẩm thay đổi và test không còn đúng, cập nhật test theo yêu cầu mới hoặc đề xuất thay thế; không đánh dấu ổn định một kịch bản đã lỗi thời.

## 4. Xác minh test độc lập trước khi đưa vào suite

Trước tiên, chạy test riêng với fixture sạch trên build có bản sửa. Mục tiêu là xác nhận test tự chuẩn bị dữ liệu, tự kiểm tra kết quả và tự dọn tài nguyên.

Kiểm tra:

- Test có thể chạy độc lập từ trạng thái ban đầu đã xác định.
- Fixture có ID riêng hoặc namespace theo run/test.
- Test không phụ thuộc thứ tự của test khác.
- Assertion kiểm tra trạng thái cuối có ý nghĩa, không dựa vào nội dung trung gian chưa ổn định.
- Promise, listener, timer, browser context và tiến trình nền được quản lý đầy đủ.
- Teardown chạy khi assertion fail và an toàn khi gọi nhiều lần.
- Timeout đủ để phản ánh điều kiện CI, nhưng không che tác vụ bị treo.
- Kết quả pass/fail có thông báo và artifact đủ để điều tra.

Chạy riêng nhiều lần với cùng điều kiện để kiểm tra tính lặp lại ban đầu. Sau đó chạy với seed dữ liệu từng gây lỗi và một số seed biên. Nếu test chỉ pass khi chạy trong một suite hoặc cần dữ liệu do test khác tạo, chưa đủ điều kiện khôi phục.

## 5. Xác minh thứ tự và seed

Test trở lại gate phải không phụ thuộc một thứ tự may mắn. Chiến dịch cần bao gồm:

1. Thứ tự mặc định của runner.
2. Thứ tự từng gây ra lỗi.
3. Thứ tự đảo ngược hoặc test nghi vấn được đặt trước/sau test từng gây nhiễu.
4. Một số thứ tự ngẫu nhiên với seed được lưu.
5. Seed dữ liệu cũ từng tạo lỗi.
6. Seed baseline và dữ liệu biên phù hợp với hành vi được kiểm tra.

Giữ riêng `data_seed` và `order_seed`. Seed dữ liệu điều khiển fixture; seed thứ tự điều khiển lịch test. Nếu cả hai dùng chung một random stream, thay đổi thứ tự có thể làm dữ liệu cũng thay đổi, khiến kết quả khó giải thích.

Lưu danh sách test thực tế theo thứ tự chạy cùng seed. Không chỉ ghi seed, vì phiên bản runner hoặc thuật toán shuffle có thể thay đổi cách tạo thứ tự giữa các phiên bản.

## 6. Xác minh nhiều mức song song

Chạy tuần tự giúp kiểm tra dependency thứ tự; chạy song song giúp phát hiện shared state và race condition. Chọn mức worker theo cấu hình thực tế của CI và capacity của dependency.

| Mức | Mục tiêu kiểm tra | Bằng chứng cần xem |
|---|---|---|
| 1 worker | Test ổn định khi không có tranh chấp đồng thời | Kết quả từng lần chạy, trạng thái fixture và cleanup |
| 2 worker | Phát hiện xung đột cơ bản giữa test | Worker ID, tài nguyên dùng chung, request và thời điểm ghi |
| Mức CI thường dùng | Xác minh cấu hình sẽ chạy trong quality gate | Thời gian, retry, timeout, CPU/RAM và dependency latency |
| Tải cao có kiểm soát | Kiểm tra giới hạn tài nguyên và concurrency | OOM, throttling, connection pool, queue depth và lỗi race |

Không cần ép mọi test chạy ở mức tải cao nhất nếu đó không phải cấu hình được hỗ trợ. Tuy nhiên, test từng bị quarantine do race cần được kiểm tra ở mức song song liên quan đến lỗi gốc. Nếu chỉ pass ở một worker nhưng fail ở cấu hình CI dự kiến, chưa thể khôi phục vào gate.

Nếu không thể cô lập một tài nguyên dùng chung, cần ghi rõ giới hạn và cấu hình serialization có phạm vi hẹp. Việc chạy tuần tự có thể là giải pháp hợp lệ khi đó là giới hạn kiến trúc được hiểu rõ, nhưng phải tính vào thời gian pipeline và được phê duyệt.

## 7. Xác minh trên môi trường CI thực tế

Test có thể pass trên máy phát triển nhưng fail trên CI do browser, OS, container, CPU quota, network hoặc dependency khác nhau. Trước khi khôi phục, chạy trên loại runner và môi trường gần với gate thật.

Thông tin nên khóa hoặc lưu:

- Commit SHA, build ID và artifact/image digest.
- Runtime, browser và driver version.
- OS hoặc container image.
- Locale, timezone, encoding và feature flag.
- Worker, shard, job concurrency và timeout.
- Dữ liệu fixture, seed và namespace.
- Phiên bản service phụ thuộc, health check và quota.

Nếu test chỉ áp dụng cho một browser hoặc môi trường, ghi rõ phạm vi. Không suy rộng kết quả từ Chromium sang WebKit hoặc từ staging sang production nếu chưa có bằng chứng phù hợp.

## 8. Đặt tiêu chí chấp nhận trước khi xác minh

Tiêu chí phải được thống nhất trước chiến dịch, tránh hạ yêu cầu sau khi đã nhìn thấy kết quả. Một bộ tiêu chí tham khảo:

- Nguyên nhân quarantine đã được xác định và có thay đổi xử lý hoặc quyết định thay thế được review.
- Test pass với seed và thứ tự từng gây lỗi.
- Test pass trong các thứ tự đại diện và seed dữ liệu đã chọn.
- Test pass ở mức song song CI dự kiến sử dụng.
- Không có lần pass chỉ nhờ retry trong chiến dịch xác minh trọng yếu; mọi attempt đều được lưu.
- Không có skip, blocked hoặc abort ngoài kế hoạch mà không có quyết định xử lý.
- Không có rò rỉ fixture, dữ liệu trùng, cleanup lỗi hoặc tác vụ nền còn chạy sau test.
- Thời gian và mức tiêu thụ tài nguyên nằm trong ngưỡng vận hành.
- Log, report và artifact đủ để tái hiện mọi lần fail.
- Owner, QA và người phụ trách quality gate đã xem xét kết quả.

Không có một số lần chạy cố định phù hợp với mọi test. Chọn số lần dựa trên tần suất lỗi trước đó, mức độ quan trọng, tính khó tái hiện, chi phí và độ phủ điều kiện. Với test critical hoặc lỗi concurrency hiếm, cần chiến dịch rộng hơn và theo dõi lâu hơn. Ghi rõ số lượt chạy, điều kiện đã thử và giới hạn của kết luận.

## 9. Đưa test vào trạng thái candidate

Sau khi test đạt xác minh ban đầu, có thể đưa test vào candidate để chạy cùng pipeline thật nhưng chưa chặn merge. Giai đoạn này kiểm tra các điều kiện không dễ mô phỏng trong chiến dịch riêng: tải thực tế, nhiều job cùng chạy, dữ liệu staging, lịch CI và tương tác với các test khác.

Trong candidate:

- Chạy test trong đúng job hoặc suite dự kiến.
- Ghi kết quả như một test thông thường, bao gồm attempt đầu và retry.
- Không bỏ qua failure; phân loại fail, error, blocked hoặc aborted theo nguyên nhân.
- Theo dõi số lần chạy, tỷ lệ pass đầu tiên, duration và resource metrics.
- So sánh với test ổn định khác trong cùng job để phát hiện vấn đề môi trường chung.
- Đặt thời hạn candidate và người quyết định khôi phục.

Candidate không nên kéo dài vô thời hạn. Nếu test tiếp tục fail, quay lại điều tra hoặc cập nhật kế hoạch; nếu đạt tiêu chí và đủ quan sát, tiến hành khôi phục vào gate bắt buộc.

## 10. Khôi phục vào quality gate bắt buộc

Khi đã đủ bằng chứng, cập nhật registry hoặc cấu hình CI để test trở lại tập bắt buộc. Thực hiện thay đổi có review và xác nhận pipeline thực sự thực thi test.

Các bước:

1. Xác nhận test ID và tên hiển thị đúng với test đã được xác minh.
2. Gỡ trạng thái quarantine hoặc tag loại khỏi gate.
3. Bảo đảm test được chọn trong job bắt buộc của pull request hoặc release.
4. Kiểm tra test không còn bị loại bởi grep, filter, path pattern, tag, allowlist hoặc điều kiện môi trường.
5. Xác nhận report có record của test và kết quả không phải skipped/blocked ngoài dự kiến.
6. Kiểm tra branch protection hoặc required check đang chờ đúng job chứa test.
7. Chạy một pipeline thực tế để xác nhận thay đổi cấu hình có hiệu lực.
8. Lưu commit cấu hình gate, run ID và kết quả đầu tiên sau khi khôi phục.

Chỉ bỏ tag quarantine trong code chưa đủ. Có thể test vẫn không chạy vì job filter, test selection, shard hoặc cấu hình branch protection. Ngược lại, test có thể chạy nhưng job không nằm trong required checks. Phải kiểm tra cả hai phía: runner thực thi test và nền tảng CI dùng kết quả đó để quyết định gate.

## 11. Ví dụ quản lý trạng thái trong registry

Một registry đơn giản có thể lưu trạng thái và metadata quarantine:

```yaml
tests:
  - id: profile.save.unicode-name
    gate: required
    owner: profile-team
    tags:
      - regression
      - profile

  - id: checkout.concurrent-reservation
    gate: quarantined
    owner: checkout-team
    quarantine:
      reason: shared-inventory-race
      defect: QA-1842
      started_at: 2026-11-20
      review_by: 2026-12-18
      verification_run: null
```

Đây là cấu trúc minh họa, không phải schema chuẩn của Jest, Playwright hay một nền tảng CI. Nếu hệ thống quản lý test có trường quarantine riêng, ưu tiên dùng nguồn dữ liệu chính thức thay vì tạo registry trùng lặp. Khi khôi phục, chuyển `gate` thành `required`, lưu ngày khôi phục và liên kết run xác minh theo schema mà dự án đã chọn.

## 12. Kiểm tra pipeline không báo xanh giả

Một test được khôi phục nhưng không thực sự chạy có thể tạo cảm giác bảo vệ đã trở lại. Sau khi cập nhật gate, xác minh:

- Test xuất hiện trong danh sách test được lập lịch.
- Test có `test_execution_id`, trạng thái và duration trong report.
- Không bị skip bởi annotation hoặc điều kiện runtime.
- Không bị lọc bởi lệnh `grep`, `testPathIgnorePatterns`, tag hoặc shard selection.
- Job có chứa test là required check và trạng thái fail của job làm gate fail.
- Report thiếu hoặc rỗng được coi là lỗi cấu hình, không phải pass.
- Retry không xóa attempt fail đầu tiên.

Có thể thêm kiểm tra số lượng test tối thiểu hoặc danh sách test critical trong CI. Nếu test bắt buộc biến mất khỏi report, pipeline cần fail với thông báo cấu hình thay vì hoàn tất xanh.

## 13. Theo dõi sau khi khôi phục

Khôi phục không phải điểm kết thúc. Trong một khoảng theo dõi đã định, quan sát test trong các pull request và lịch chạy định kỳ.

Theo dõi:

- Tỷ lệ pass ngay lần đầu.
- Số lần fail, error, timeout, abort và retry.
- Phân bố duration p50/p95 và thay đổi so với trước quarantine.
- Kết quả theo seed, thứ tự, worker, browser và môi trường.
- Tỷ lệ cleanup lỗi hoặc tài nguyên rò rỉ.
- Tác động đến thời gian pipeline và tỷ lệ required check thất bại.
- Defect mới hoặc lỗi cũ tái xuất hiện.

Nếu test tái phát, mở lại điều tra và có thể quarantine lần nữa theo quy trình. Không xóa lịch sử lần khôi phục trước; lưu lần tái phát để so sánh điều kiện và đánh giá liệu nguyên nhân cũ đã quay lại hay xuất hiện một vấn đề mới.

## 14. Quy tắc tái quarantine

Test đã được khôi phục vẫn có thể trở nên flaky do thay đổi sản phẩm, dependency hoặc môi trường. Tái quarantine cần có căn cứ và giới hạn:

- Ghi lại failure mới và so sánh với lịch sử sau khôi phục.
- Xác định test đang gây nhiễu gate hay đang phát hiện regression thật.
- Nếu cần tạm gỡ khỏi gate, ghi lý do, owner, defect và hạn xem xét mới.
- Đánh giá mức độ rủi ro do mất coverage; dùng test thay thế hoặc kiểm tra thủ công có thời hạn nếu phù hợp.
- Tạo kế hoạch khôi phục mới và không gia hạn quarantine tự động mà không review.

Một lần fail đơn lẻ không nhất thiết đủ để quarantine lại. Hãy phân loại trạng thái: assertion sai ổn định có thể là regression cần chặn; lỗi môi trường có thể làm job blocked; test đã bắt đầu rồi bị hủy là aborted; kết quả không nhất quán trong điều kiện tương đương mới là dấu hiệu flaky. Quyết định cần dựa trên tác động và bằng chứng.

## 15. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Test owner | Sửa test, fixture, dữ liệu, assertion và cleanup; chuẩn bị kế hoạch xác minh |
| Developer/component owner | Sửa defect sản phẩm hoặc dependency liên quan |
| QA/verification owner | Review tiêu chí, chạy retest/regression và xác nhận bằng chứng |
| CI/platform owner | Bảo đảm test được lập lịch, artifact được lưu và required check cấu hình đúng |
| Quality gate owner | Phê duyệt khôi phục hoặc tái quarantine theo chính sách |

Với nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng cần ghi rõ ai chịu trách nhiệm quyết định cuối. Không để test ở trạng thái candidate hoặc quarantined mà không có owner.

## 16. Chỉ số quản lý quarantine và khôi phục

Theo dõi số liệu để biết test nào bị loại lâu, khôi phục có hiệu quả hay không và gate có đang mất coverage.

| Chỉ số | Ý nghĩa |
|---|---|
| Số test đang quarantine | Quy mô coverage tạm thời bị loại khỏi gate |
| Tuổi quarantine | Thời gian test ở ngoài gate; phát hiện test bị bỏ quên |
| Quarantine overdue | Số test quá hạn review hoặc chưa có owner |
| Time to restore | Thời gian từ quarantine đến khi trở lại required |
| First-attempt pass rate sau restore | Độ ổn định sau khi khôi phục |
| Re-quarantine rate | Tỷ lệ test lại phải quarantine sau khi được khôi phục |
| Required coverage | Tỷ lệ test critical được thực thi trong gate bắt buộc |
| Gate duration impact | Ảnh hưởng của test được khôi phục đến thời gian pipeline |

Định nghĩa rõ mẫu số và khoảng thời gian. Ví dụ, first-attempt pass rate nên loại retry khỏi kết quả lần đầu nhưng vẫn báo cáo số retry riêng. Không tính test quarantined như thể chúng đã pass; báo cáo coverage phải cho thấy rõ phần test không tham gia gate.

## 17. Checklist trước khi khôi phục

- [ ] Lý do quarantine ban đầu đã được xác định bằng bằng chứng.
- [ ] Nguyên nhân đã được sửa hoặc có quyết định thay thế được review.
- [ ] Test chạy độc lập với fixture sạch và tự cleanup.
- [ ] Seed dữ liệu từng gây lỗi và seed biên đã được kiểm tra.
- [ ] Thứ tự mặc định, đảo ngược và random có seed đã được kiểm tra.
- [ ] Mức tuần tự và mức song song CI dự kiến đã được kiểm tra.
- [ ] Test pass trên môi trường, browser/runtime và dependency phù hợp.
- [ ] Không có pass chỉ nhờ retry; attempt đầu được lưu.
- [ ] Artifact và metadata đủ để tái lập mọi failure.
- [ ] Owner và người phê duyệt quality gate đã xác nhận.
- [ ] Tag/filter/registry quarantine đã được gỡ đúng phạm vi.
- [ ] Test thực sự xuất hiện trong required job và branch protection.
- [ ] Đã chạy pipeline sau thay đổi và xác nhận report có test.
- [ ] Có kế hoạch theo dõi và điều kiện tái quarantine.

Khôi phục test vào bộ bắt buộc sau khi xác minh giúp đưa coverage trở lại mà vẫn giữ chất lượng tín hiệu của CI. Khi quarantine có thời hạn, nguyên nhân được sửa, test được kiểm tra qua seed/thứ tự/concurrency và pipeline chứng minh test thật sự nằm trong required check, nhóm có thể tin cậy hơn vào quality gate và phát hiện sớm regression sau này.
