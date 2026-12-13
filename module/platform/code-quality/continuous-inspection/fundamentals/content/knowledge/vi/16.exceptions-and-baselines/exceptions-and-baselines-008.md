# Không tái tạo đường cơ sở tự động để che vấn đề mới

Trong đánh giá chất lượng mã liên tục, đường cơ sở (baseline) là mốc tham chiếu để xác định phần mã mới, so sánh metric hoặc nhận diện finding đã tồn tại trước một thay đổi. Baseline giúp dự án lâu năm tiếp tục cải thiện mà không buộc mọi pull request (PR) phải giải quyết toàn bộ nợ kỹ thuật lịch sử. Tuy nhiên, nếu hệ thống tự động tạo lại baseline mỗi khi Quality Gate thất bại, thiếu dữ liệu hoặc phát hiện finding mới, các vấn đề vừa phát sinh có thể bị chuyển thành “vấn đề cũ” và không còn được kiểm soát như dự kiến.

Baseline không phải công cụ để làm sạch báo cáo. Nó là một mốc có nguồn gốc, phạm vi và thời điểm xác định. Việc thay đổi mốc tham chiếu có thể làm thay đổi cách hệ thống phân loại mã mới, issue mới và xu hướng metric dù source code không đổi. Vì vậy, baseline cần được quản lý có phiên bản, có lý do và có người chịu trách nhiệm. Khi baseline thiếu hoặc không hợp lệ, hệ thống phải báo rõ tình trạng và điều tra nguyên nhân; không tự lấy commit hiện tại làm baseline để tạo kết quả đạt giả tạo.

## 1. Baseline là gì và dùng để làm gì?

Baseline là trạng thái tham chiếu được chọn để so sánh một lần phân tích hiện tại. Tùy công cụ và mục đích, baseline có thể là một commit, nhánh tham chiếu, tag phát hành, mốc thời gian hoặc snapshot của kết quả phân tích.

Baseline thường phục vụ ba mục tiêu:

- **Xác định mã mới:** nhận diện dòng hoặc phần mã được thêm/sửa kể từ mốc tham chiếu, thường để đánh giá PR và new-code Quality Gate.
- **Phân biệt finding mới và finding đã tồn tại:** xác định vấn đề nào xuất hiện sau baseline và vấn đề nào thuộc nợ kỹ thuật trước đó.
- **So sánh metric theo thời gian:** theo dõi coverage, duplication, complexity hoặc các chỉ số khác giữa những lần phân tích có phạm vi tương thích.

Ví dụ, một repository lâu năm có hàng trăm issue cũ. Nhóm chọn một commit trên nhánh chính làm baseline. PR mới chỉ bị đánh giá theo finding phát sinh trong phần thay đổi so với commit đó. Các issue cũ vẫn được lưu và theo dõi trong backlog, nhưng không tự động quy thành lỗi mới của PR hiện tại.

Baseline trả lời câu hỏi “so sánh với mốc nào?”. Nó không tự trả lời issue có nguy hiểm hay không, có phải false positive hay không, hoặc có nên chấp nhận ngoại lệ hay không. Những quyết định đó cần bằng chứng và quy trình riêng.

## 2. Các loại baseline thường gặp

Không phải mọi công cụ đều dùng cùng một tên gọi. Cần xác định chính xác loại baseline đang được cấu hình và metric/finding nào phụ thuộc vào nó.

| Loại baseline | Mốc tham chiếu | Mục đích thường dùng | Điểm cần lưu ý |
|---|---|---|---|
| SCM commit baseline | Một commit SHA cụ thể | So sánh diff giữa hai phiên bản mã | Commit phải tồn tại và thuộc đúng repository |
| Target branch baseline | Nhánh đích của PR tại thời điểm phân tích | Xác định thay đổi của PR so với nhánh sẽ merge | Nhánh có thể tiến lên; cần ghi commit đích thực tế của lần chạy |
| Release/version baseline | Tag hoặc phiên bản phát hành trước | Đo thay đổi kể từ lần phát hành | Cần quy định tag nào là mốc và cách xử lý hotfix |
| Date/new-code period baseline | Một ngày hoặc thời điểm bắt đầu | Theo dõi mã mới trong một giai đoạn | Đồng hồ, timezone và cách xử lý commit cũ cần nhất quán |
| Analysis snapshot baseline | Snapshot metric/finding của một lần phân tích | So sánh xu hướng hoặc trạng thái chất lượng | Phải lưu cấu hình và phiên bản công cụ tạo snapshot |
| Legacy issue baseline | Tập finding được ghi nhận là đã tồn tại tại một thời điểm | Quản lý nợ kỹ thuật cũ trong khi kiểm soát finding mới | Không được dùng để miễn trừ vấn đề mới hoặc xóa lịch sử issue |

Một dự án có thể dùng nhiều loại baseline cùng lúc. Ví dụ, PR dùng target branch commit để xác định diff; dashboard xu hướng dùng snapshot theo release; backlog legacy lưu danh sách finding cũ. Không nên gọi chung tất cả là “baseline” mà không nói rõ loại và mục đích.

## 3. Baseline ảnh hưởng việc nhận diện mã mới và finding mới thế nào?

Giả sử commit `A` là baseline và commit `B` là phiên bản PR. Scanner so sánh hai trạng thái để xác định phần mã mới hoặc thay đổi. Finding ở phần thay đổi có thể được xem là finding mới; finding đã tồn tại trong baseline có thể được phân loại là legacy.

```mermaid
flowchart LR
    A[Baseline commit A] --> C[So sánh SCM và kết quả phân tích]
    B[PR commit B] --> C
    C --> D[Mã mới / phần thay đổi]
    C --> E[Finding đã tồn tại]
    D --> F[New-code Quality Gate]
    E --> G[Legacy backlog và theo dõi riêng]
```

Việc phân loại phụ thuộc cách công cụ nhận diện diff, rename, issue fingerprint và phạm vi phân tích. Nếu baseline sai, kết quả có thể sai theo:

- Baseline trỏ đến commit hiện tại: diff có thể rỗng, khiến phần mã mới không còn được đánh giá.
- Baseline quá mới: một số thay đổi và finding vừa phát sinh bị xem là đã tồn tại.
- Baseline quá cũ hoặc sai nhánh: nhiều thay đổi không liên quan có thể bị tính vào mã mới.
- Baseline thiếu lịch sử SCM: công cụ có thể không xác định được blame hoặc quan hệ giữa các phiên bản.
- Baseline snapshot dùng profile khác: số finding và metric có thể không so sánh trực tiếp được.

Baseline mới hơn không có nghĩa chất lượng tốt hơn. Nó chỉ thay đổi mốc dùng để phân loại và so sánh.

## 4. Vì sao tự động tái tạo baseline có thể che vấn đề mới?

Một số pipeline được cấu hình để tạo baseline khi không tìm thấy file tham chiếu, khi scanner trả lỗi hoặc khi có thay đổi branch. Nếu logic fallback lấy chính commit đang được kiểm tra làm baseline, hệ thống có thể so sánh một phiên bản với chính nó. Diff trở nên rỗng hoặc rất nhỏ; issue vừa được đưa vào code có thể không còn được phân loại là mới.

Ví dụ:

1. PR thêm một nhánh xử lý lỗi sai và scanner phát hiện finding mới.
2. Quality Gate thất bại vì finding mới thuộc mức bị chặn.
3. Một script tự động tạo lại baseline từ commit PR hiện tại để “khôi phục” trạng thái phân tích.
4. Lần chạy tiếp theo so sánh commit với baseline mới, nên finding có thể được xem là đã tồn tại từ trước.
5. Gate chuyển sang Passed hoặc không còn đánh giá finding đó trong phạm vi mã mới, dù source code và rủi ro không được sửa.

Đây là thay đổi cách phân loại, không phải cải thiện chất lượng. Tương tự, nếu baseline metric được tái tạo từ kết quả hiện tại sau khi coverage giảm, dashboard có thể bắt đầu chuỗi mới ở mức thấp hơn và làm mất dấu suy giảm vừa xảy ra.

### Các kiểu reset nguy hiểm

- Tự đặt baseline bằng `HEAD` khi không tìm thấy reference branch.
- Tạo snapshot mới ngay sau khi gate fail mà không review finding.
- Xóa rồi tạo lại issue baseline để biến toàn bộ issue hiện tại thành legacy.
- Đặt lại ngày bắt đầu new-code period mỗi khi pipeline thất bại.
- Chuyển sang nhánh hoặc project key khác khi phân tích lỗi mà không kiểm tra phạm vi.
- Tạo baseline rỗng khi scanner không đọc được SCM history hoặc report.
- Coi trạng thái “không có dữ liệu” như một baseline hợp lệ với zero finding.

Những hành vi này có thể khiến dashboard vẫn xanh trong khi khả năng phát hiện vấn đề mới đã bị suy yếu.

## 5. Phân biệt baseline update hợp lệ và baseline reset để né lỗi

Baseline có thể cần thay đổi trong vòng đời dự án. Điều quan trọng là lý do, thời điểm và cách thực hiện.

| Tình huống | Có thể cập nhật baseline? | Cách xử lý phù hợp |
|---|---|---|
| PR target branch tiến lên commit mới | Có, theo quy tắc PR đã định nghĩa | Ghi target commit mới và chạy lại phân tích trên diff mới |
| Dự án chọn release mới làm mốc cho chu kỳ tiếp theo | Có | Phê duyệt mốc release, lưu snapshot cũ và ghi nhận ngày hiệu lực |
| Hoàn thành chương trình giảm nợ legacy | Có thể | Xác nhận issue đã xử lý, lưu danh sách còn mở và tạo mốc mới có audit trail |
| Repository được di chuyển hoặc đổi định danh | Có thể cần migration | Ánh xạ lịch sử, xác minh commit và issue identity trước khi chuyển |
| Scanner/profile thay đổi cách tính metric | Có thể cần baseline kỹ thuật mới | Đánh giá hồi cứu, tách chuỗi metric nếu không tương thích và ghi phiên bản |
| Gate thất bại do finding mới | Không phải lý do hợp lệ để reset | Sửa vấn đề, xác minh false positive hoặc dùng ngoại lệ có kiểm soát |
| Baseline không tìm thấy do lỗi checkout | Không được tự tạo từ commit hiện tại | Sửa SCM checkout hoặc khôi phục baseline đã lưu |
| Coverage report bị thiếu | Không được tái tạo baseline để bỏ qua | Sửa bước tạo/import report; để trạng thái chưa đánh giá theo chính sách |

### Thay đổi reference tự nhiên trong PR

Khi nhánh đích nhận commit mới, việc dùng target branch tại thời điểm phân tích có thể là hành vi đúng. Đây là cập nhật reference theo quy trình đã định nghĩa, không phải reset để che issue. Pipeline cần ghi rõ target commit được dùng, chạy lại phân tích trên diff mới và không tự biến finding của PR thành legacy chỉ vì gate đang thất bại.

### Tạo baseline mới sau khi cải thiện legacy

Một nhóm có thể chọn mốc mới sau khi đã xử lý một đợt nợ kỹ thuật. Tuy nhiên, việc tạo mốc không xóa trách nhiệm với finding còn tồn tại. Danh sách issue chưa giải quyết, ngoại lệ đang hiệu lực và rủi ro còn lại phải tiếp tục được theo dõi ở backlog hoặc hệ thống tương ứng. Baseline mới chỉ xác định phạm vi kiểm soát trong giai đoạn tiếp theo.

## 6. Xử lý khi baseline bị thiếu, sai hoặc không thể đọc

Baseline không hợp lệ là vấn đề về dữ liệu hoặc cấu hình phân tích. Không được mặc định rằng không có baseline đồng nghĩa không có vấn đề.

### Kiểm tra theo thứ tự

1. **Xác định loại baseline:** commit, branch, release, date, snapshot hay legacy issue set.
2. **Kiểm tra định danh:** repository/project key, branch, commit SHA, tag hoặc thời điểm có đúng không.
3. **Kiểm tra SCM:** commit có tồn tại, checkout có đủ lịch sử, target branch có được fetch và metadata có được scanner nhận không.
4. **Kiểm tra quyền và lưu trữ:** snapshot hoặc artifact có bị xóa, hết hạn, đổi quyền hoặc di chuyển không.
5. **Kiểm tra tương thích:** scanner, plugin, language analyzer, rule/profile và exclusions có thay đổi không.
6. **Kiểm tra log:** phân biệt lỗi không tìm thấy baseline với lỗi parser, network, authentication hoặc report import.
7. **Khôi phục mốc đã biết:** nếu baseline hợp lệ đã được lưu, phục hồi đúng phiên bản và xác minh checksum/metadata.
8. **Chạy lại phân tích:** liên kết kết quả mới với commit và baseline đã xác nhận.

Nếu chưa khôi phục được, trạng thái nên là `unknown`, `not_evaluated` hoặc lỗi CI theo chính sách. Với gate bắt buộc, có thể áp dụng fail-closed để không cho merge khi thiếu bằng chứng. Không chuyển trạng thái thiếu dữ liệu thành Passed.

### Không tự fallback sang HEAD

Một fallback an toàn cần giữ nguyên mốc tham chiếu đã cấu hình hoặc báo lỗi rõ ràng. Nếu reference branch không tồn tại, pipeline nên báo `BASELINE_NOT_FOUND` hoặc trạng thái tương đương, ghi branch/commit cần tìm và dừng điều kiện phụ thuộc vào baseline. Người vận hành có thể sửa cấu hình, fetch đúng nhánh hoặc phục hồi snapshot đã lưu.

## 7. Những metadata cần lưu cùng baseline

Để baseline có thể tái sử dụng và giải thích được, nên lưu metadata tối thiểu:

- Project/repository identifier và branch hoặc scope.
- Loại baseline và reference được sử dụng.
- Commit SHA, tag hoặc timestamp; với target branch cần lưu commit đích thực tế.
- Inspection run ID và thời điểm tạo.
- Scanner version, plugin/language analyzer version.
- Quality profile, rule set, gate version và exclusions.
- Metric snapshot, finding identity/fingerprint và trạng thái tương ứng nếu baseline là analysis snapshot.
- Người hoặc automation tạo baseline, người phê duyệt và lý do.
- Checksum hoặc định danh bất biến của artifact nếu nền tảng hỗ trợ.

Ví dụ metadata khái niệm:

```yaml
baseline:
  id: payments-main-2026-12-01
  type: scm_commit
  repository: payments-service
  branch: main
  commit_sha: 4b9e8d2a...
  created_at: "2026-12-01T10:00:00Z"
  created_by: release-quality-process
  approved_by: engineering-quality-owner
  reason: "Mốc đầu chu kỳ cải thiện chất lượng quý mới."
  analysis:
    scanner_version: "x.y.z"
    profile_version: backend-profile-12
    gate_version: pull-request-gate-5
    exclusions_version: exclusions-3
  artifact_digest: sha256:...
```

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Không đưa secret, token hoặc dữ liệu nhạy cảm vào metadata. Nếu baseline chỉ là SCM commit, không cần giả vờ rằng nó chứa metric snapshot; ghi đúng loại và các trường thực sự có.

## 8. Quy trình cập nhật baseline có kiểm soát

Khi có lý do hợp lệ để thay đổi baseline, hãy xử lý như một thay đổi cấu hình chất lượng có ảnh hưởng đến kết quả CI.

1. **Mở đề xuất:** nêu baseline hiện tại, baseline mới dự kiến, mục đích và phạm vi.
2. **Thu thập bằng chứng:** liên kết commit, release, analysis run, report và danh sách finding/metric bị ảnh hưởng.
3. **Đối chiếu trước/sau:** xác định finding nào chuyển trạng thái, metric nào thay đổi và điều kiện gate nào bị tác động.
4. **Giữ lại vấn đề còn mở:** xuất hoặc lưu danh sách legacy issue, ngoại lệ, owner và hạn xử lý.
5. **Đánh giá rủi ro:** xác định có finding mới nào bị phân loại thành cũ hoặc metric nào mất khả năng so sánh không.
6. **Review và phê duyệt:** nhờ code-quality owner, maintainer hoặc người chịu trách nhiệm theo phạm vi xem xét.
7. **Tạo snapshot bất biến:** ghi ID, reference, commit, cấu hình, thời điểm và lý do.
8. **Triển khai theo phạm vi:** cập nhật project/branch được chỉ định; không thay đổi baseline của repository khác ngoài ý định.
9. **Xác minh sau cập nhật:** chạy lại phân tích, kiểm tra new-code diff, finding và Quality Gate.
10. **Theo dõi:** xem các PR tiếp theo có được phân loại đúng và dashboard còn giữ được lịch sử không.

Nếu kết quả sau cập nhật khác đáng kể, cần giải thích nguyên nhân bằng diff và metadata. Không đóng đề xuất chỉ vì gate đã chuyển sang Passed.

## 9. Baseline, exception và suppression không phải một khái niệm

Baseline xác định mốc so sánh. Exception là quyết định có thẩm quyền chấp nhận một rủi ro hoặc vi phạm trong phạm vi và thời hạn cụ thể. Suppression là cơ chế giới hạn hoặc loại bỏ một finding khỏi kết quả theo quy tắc của công cụ. Ba cơ chế không thể thay thế cho nhau.

| Cơ chế | Chức năng | Điều không nên làm |
|---|---|---|
| Baseline | Xác định phần mới/cũ hoặc mốc metric | Đẩy baseline lên hiện tại để finding mới biến thành legacy |
| Exception | Ghi nhận rủi ro được chấp nhận có phê duyệt | Dùng ngoại lệ vô thời hạn để né sửa vấn đề |
| Suppression | Bỏ qua finding cụ thể theo phạm vi đã xác định | Tắt rule rộng chỉ vì một cảnh báo khó xử lý |
| False positive disposition | Xác nhận finding không phản ánh vấn đề trong ngữ cảnh đã kiểm tra | Gắn false positive vì muốn gate đạt hoặc sửa quá tốn công |

Nếu một finding mới cần được chấp nhận tạm thời, giữ baseline nguyên trạng và tạo exception có owner, lý do, biện pháp giảm thiểu và ngày xem lại. Khi finding là false positive, lưu bằng chứng và suppression hẹp nếu quy trình cho phép. Không reset baseline để thay cho một trong hai quyết định này.

## 10. Liên hệ baseline với Quality Gate

Quality Gate thường đánh giá điều kiện trên mã mới, toàn dự án hoặc một phạm vi đã cấu hình. Baseline xác định phần dữ liệu nào thuộc phạm vi đó. Vì vậy, gate có thể hoạt động đúng về mặt logic nhưng vẫn đưa ra quyết định sai nếu baseline không đúng.

Một PR gate nên:

- Xác nhận target branch và commit baseline trước khi phân tích.
- Ghi lại commit SHA của source và target.
- Dùng cùng quy tắc xác định new code giữa các lần chạy tương thích.
- Kiểm tra SCM metadata và report bắt buộc đã có.
- Trả trạng thái Pending/Unknown/Error khi baseline không sẵn sàng.
- Không tự động tạo baseline mới để xử lý gate fail.
- Hiển thị baseline ID/reference cùng finding và metric trong kết quả PR.

Gate có thể đánh giá riêng issue mới và metric mã mới; dashboard toàn dự án vẫn theo dõi issue legacy. Khi baseline đổi hợp lệ, cần đánh dấu mốc thay đổi để người xem không hiểu nhầm xu hướng.

## 11. Ví dụ: PR bị chặn vì finding mới

Một PR thêm xử lý dữ liệu thanh toán. Scanner phát hiện một finding mới liên quan đến việc bỏ qua kết quả lỗi từ provider. Gate được cấu hình không cho merge khi có finding mới ở mức nghiêm trọng.

Pipeline hiện có một bước tự động tạo baseline nếu không tìm thấy file cache. Do cache bị xóa, script dùng commit PR hiện tại để tạo baseline mới. Lần phân tích tiếp theo không còn xem finding là mới và gate chuyển sang Passed. Tuy nhiên, code vẫn bỏ qua lỗi và rủi ro vẫn còn.

Quy trình đúng cần:

1. Giữ nguyên baseline đã được phê duyệt hoặc khôi phục snapshot từ artifact store.
2. Xác minh commit target và source, SCM history và log scanner.
3. Chạy lại phân tích với baseline hợp lệ.
4. Xác nhận finding vẫn được phân loại là mới.
5. Sửa logic và bổ sung regression test nếu điều kiện có thể tái xuất hiện.
6. Chạy CI trên commit mới và kiểm tra gate bằng cùng chính sách.

Nếu không thể khôi phục baseline, pipeline cần giữ trạng thái chưa đánh giá và yêu cầu xử lý cấu hình. Không được coi lần chạy thiếu baseline là một lần phân tích sạch.

## 12. Theo dõi lịch sử và xu hướng sau khi baseline thay đổi

Một dashboard đáng tin cậy phải cho người xem biết mốc tham chiếu nào được dùng cho từng giai đoạn. Khi baseline thay đổi, hãy tạo một sự kiện trên lịch sử hoặc tách chuỗi metric để tránh nối dữ liệu không tương thích.

Theo dõi:

- Baseline ID, loại baseline và thời điểm hiệu lực.
- Số finding mới phát sinh trước và sau thay đổi.
- Số finding legacy còn mở, đã sửa và được chấp nhận ngoại lệ.
- Coverage, duplication, complexity theo cùng định nghĩa và phạm vi.
- Scanner/profile/gate version và exclusions.
- Lý do thay đổi baseline, người phê duyệt và report đánh giá tác động.
- Những lần phân tích không thể đánh giá do baseline hoặc SCM metadata thiếu.

Nếu cần so sánh trước/sau khi nâng scanner, có thể chạy hồi cứu trên cùng commit bằng cả cấu hình cũ và mới. Điều đó giúp tách thay đổi do toolchain khỏi thay đổi do source. Không ghi đè kết quả cũ; lưu mỗi run cùng cấu hình của nó.

## 13. Những lỗi thường gặp khi quản lý baseline

1. **Tự lấy HEAD làm baseline khi reference mất:** làm diff rỗng và có thể che finding mới.
2. **Reset baseline ngay sau gate fail:** thay đổi phân loại thay vì xử lý vấn đề.
3. **Không lưu target commit của PR:** khó giải thích vì sao hai lần chạy có phạm vi mã mới khác nhau.
4. **Dùng snapshot tạo bởi profile khác:** so sánh finding và metric không tương thích.
5. **Coi thiếu report là baseline sạch:** biến dữ liệu chưa biết thành kết luận đạt.
6. **Xóa issue legacy khi tạo baseline mới:** làm mất trách nhiệm và lịch sử nợ kỹ thuật.
7. **Dùng baseline thay cho exception:** không có owner, lý do hoặc thời hạn cho rủi ro được chấp nhận.
8. **Không giữ phiên bản baseline:** không thể tái hiện quyết định gate trong quá khứ.
9. **Không đánh dấu mốc thay đổi trên dashboard:** người xem hiểu nhầm metric tăng/giảm là do chất lượng mã.
10. **Cập nhật baseline toàn hệ thống vì một PR:** tác động ngoài phạm vi và làm sai kết quả của nhóm khác.

## 14. Checklist trước khi tạo hoặc cập nhật baseline

- [ ] Loại baseline và mục đích sử dụng đã được xác định rõ.
- [ ] Repository, project, branch, commit hoặc thời điểm tham chiếu chính xác.
- [ ] Có lý do thay đổi độc lập với việc gate đang thất bại.
- [ ] Finding và metric bị ảnh hưởng đã được đối chiếu trước/sau.
- [ ] Danh sách legacy issue và exception còn mở vẫn được lưu.
- [ ] Scanner, profile, gate, exclusions và phạm vi phân tích đã được ghi nhận.
- [ ] Có người review/phê duyệt theo chính sách.
- [ ] Snapshot hoặc reference có định danh và lịch sử bất biến.
- [ ] Pipeline không fallback sang HEAD khi baseline bị thiếu.
- [ ] Kết quả phân tích sau cập nhật gắn đúng commit và baseline mới.
- [ ] Dashboard đánh dấu mốc thay đổi để bảo toàn khả năng so sánh.

## 15. Nguyên tắc thực hành

- Dùng baseline làm mốc tham chiếu có nguồn gốc, không dùng nó để làm sạch finding.
- Phân biệt SCM baseline, target branch, release baseline, analysis snapshot và legacy issue baseline.
- Không tự tạo baseline từ commit hiện tại khi reference thiếu hoặc Quality Gate thất bại.
- Khi baseline không sẵn sàng, báo Unknown/Not Evaluated hoặc lỗi theo chính sách; không mặc định Passed.
- Khôi phục đúng baseline đã lưu trước khi cân nhắc tạo mốc mới.
- Chỉ cập nhật baseline vì lý do có thể giải thích, có bằng chứng và được phê duyệt.
- Giữ issue legacy, exception và lịch sử metric sau khi chuyển sang baseline mới.
- Version hóa baseline cùng scanner, profile, gate và exclusions.
- Gắn từng kết quả với source commit, target commit, baseline ID và inspection run.
- Dùng exception cho rủi ro được chấp nhận và suppression cho finding đã xác minh theo phạm vi hẹp; không dùng reset baseline thay thế.

Baseline đáng tin cậy giúp nhóm phân biệt vấn đề mới với nợ kỹ thuật đã tồn tại. Tự động tái tạo baseline khi gặp lỗi có thể làm mất ranh giới đó và khiến Quality Gate báo đạt dù code không được cải thiện. Khi giữ mốc tham chiếu bất biến, xử lý trạng thái thiếu dữ liệu một cách minh bạch và quản lý mọi thay đổi bằng bằng chứng, nhóm có thể tiếp tục cải thiện codebase mà không che khuất vấn đề mới.
