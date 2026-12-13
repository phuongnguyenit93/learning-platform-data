# Thay đổi cổng có kiểm soát thay vì hạ ngưỡng để vượt qua lỗi

Quality Gate là chính sách dùng để quyết định một thay đổi có đáp ứng yêu cầu chất lượng đã thống nhất hay không. Khi gate thất bại, phản ứng đúng là tìm hiểu điều kiện nào không đạt, kiểm tra bằng chứng và xử lý nguyên nhân. Hạ ngưỡng ngay để PR chuyển sang màu xanh có thể che khuất vấn đề, làm suy yếu chính sách và khiến kết quả giữa các commit không còn so sánh được.

Điều đó không có nghĩa Quality Gate phải giữ nguyên mãi mãi. Ngưỡng, rule và phạm vi đánh giá cần được hiệu chỉnh khi dự án thay đổi, khi dữ liệu cho thấy rule gây nhiễu, khi baseline được cải thiện hoặc khi yêu cầu rủi ro thay đổi. Khác biệt nằm ở cách ra quyết định: **một thay đổi gate hợp lệ phải có lý do, bằng chứng, người phê duyệt, phạm vi, phiên bản và kế hoạch kiểm tra tác động**. Thay đổi chỉ để làm một lần chạy đang thất bại thành đạt mà không giải quyết nguyên nhân là hành vi né chính sách.

## 1. Vì sao không nên hạ ngưỡng chỉ để PR đạt?

Giả sử Quality Gate yêu cầu coverage của mã mới đạt ít nhất 80%. Một PR chỉ đạt 72%. Nếu nhóm hạ ngưỡng xuống 70% ngay trong lúc review, gate sẽ chuyển sang Passed nhưng test chưa được bổ sung và rủi ro chưa được xử lý. Trạng thái mới chỉ phản ánh cấu hình đã bị thay đổi, không chứng minh mã tốt hơn.

Hạ ngưỡng tùy tiện có thể tạo ra các hậu quả sau:

- **Che giấu nguyên nhân:** nhóm không biết test còn thiếu, report sai, baseline không đúng hay scanner gặp lỗi.
- **Làm suy yếu chuẩn chung:** PR sau có thể đưa vào nhiều vấn đề hơn vì điều kiện bảo vệ đã thấp đi.
- **Mất khả năng so sánh:** cùng một commit có thể đạt ở lần chạy sau chỉ vì ngưỡng đổi, dù mã nguồn và bằng chứng không thay đổi.
- **Tạo tiền lệ né gate:** khi gặp áp lực deadline, nhóm có thể quen sửa chính sách thay vì xử lý chất lượng.
- **Che khuất rủi ro tích lũy:** nhiều lần nới ngưỡng nhỏ có thể làm chất lượng codebase suy giảm mà dashboard vẫn hiển thị trạng thái đạt.
- **Làm sai lệch trách nhiệm:** reviewer khó biết một PR đạt vì đã sửa đúng hay vì tiêu chuẩn đã được hạ.

Gate không phải mục tiêu để tối ưu màu xanh. Nó là cơ chế thực thi chính sách chất lượng. Kết quả Passed chỉ có ý nghĩa khi điều kiện được áp dụng đúng, dữ liệu đầy đủ và cấu hình có nguồn gốc rõ ràng.

## 2. Phân biệt sửa mã, sửa dữ liệu và thay đổi chính sách

Khi gate thất bại, cần xác định đúng loại nguyên nhân trước khi chọn hành động. Không phải mọi thất bại đều có nghĩa mã nguồn cần sửa; cũng không phải mọi trường hợp đều cần thay đổi gate.

| Nguyên nhân | Dấu hiệu | Hành động phù hợp |
|---|---|---|
| Mã mới thực sự vi phạm điều kiện | Finding có vị trí hợp lệ, test cho thấy thiếu nhánh, metric không đạt theo phạm vi đúng | Sửa mã, bổ sung test hoặc tái cấu trúc; chạy lại trên commit mới |
| Dữ liệu đầu vào thiếu hoặc sai | Coverage report không có, artifact không được nạp, baseline không xác định | Sửa bước tạo/thu thập dữ liệu; giữ trạng thái chưa đánh giá hoặc lỗi theo chính sách |
| Lỗi công cụ hoặc hạ tầng | Scanner lỗi, parser không xử lý được report, dịch vụ phân tích không sẵn sàng | Điều tra job, phiên bản và kết nối; chạy lại sau khi khắc phục |
| Rule báo nhầm | Bằng chứng cho thấy điều kiện cảnh báo không áp dụng trong ngữ cảnh cụ thể | Xác minh false positive, ghi lý do và tạo suppression có phạm vi hẹp nếu cần |
| Chính sách không còn phù hợp | Ngưỡng không phản ánh mục tiêu hiện tại, rule tạo nhiễu có hệ thống hoặc phạm vi gate không đúng | Đề xuất thay đổi gate qua quy trình có kiểm soát và đánh giá tác động |
| Rủi ro được chấp nhận có chủ đích | Vấn đề có thật nhưng có lý do nghiệp vụ và biện pháp giảm thiểu | Tạo ngoại lệ có người phê duyệt, owner, thời hạn và điều kiện xem xét lại |

Ví dụ, coverage của PR là 72% nhưng báo cáo chỉ bao gồm một module do job test khác bị bỏ qua. Đây là vấn đề dữ liệu và pipeline; hạ ngưỡng coverage không khắc phục được report thiếu. Nếu report đầy đủ và test thực sự bỏ qua nhánh quan trọng, cần bổ sung test. Nếu sau nhiều lần áp dụng, ngưỡng được chứng minh là không phù hợp với loại mã được phân tích, nhóm có thể đề xuất hiệu chỉnh chính sách riêng biệt.

## 3. Thế nào là một thay đổi Quality Gate hợp lệ?

Một thay đổi gate hợp lệ là thay đổi có mục tiêu rõ ràng, dựa trên dữ liệu, được xem xét bởi đúng người và có thể truy nguyên. Trước khi chỉnh sửa, người đề xuất cần trả lời:

1. Vấn đề nào trong gate hiện tại cần giải quyết?
2. Bằng chứng nào cho thấy điều kiện hiện tại không còn phù hợp hoặc đang hoạt động sai?
3. Thay đổi tác động đến metric, rule, module, nhánh hoặc loại PR nào?
4. Rủi ro nào tăng hoặc giảm khi áp dụng thay đổi?
5. Có thể giải quyết bằng sửa mã, sửa report, cấu hình scanner hoặc ngoại lệ hẹp không?
6. Ai phê duyệt và ai chịu trách nhiệm theo dõi sau khi thay đổi?
7. Thay đổi có hiệu lực từ thời điểm/phiên bản nào và có cách quay lại không?

Các lý do hợp lệ có thể gồm:

- Dự án bổ sung ngôn ngữ hoặc loại thành phần mới có đặc điểm đo lường khác.
- Scanner nâng cấp và thay đổi định nghĩa hoặc thuật toán metric; cần hiệu chỉnh để giữ mục tiêu chất lượng tương đương.
- Baseline toàn dự án đã được cải thiện đủ để nâng tiêu chuẩn coverage hoặc duplication.
- Rule có false positive lặp lại và bằng chứng cho thấy tham số hoặc phạm vi hiện tại chưa phù hợp.
- Gate đang đánh giá nhầm mã sinh tự động hoặc vùng không thuộc phạm vi quản lý.
- Chính sách bảo mật, độ tin cậy hoặc yêu cầu phát hành thay đổi.

Các lý do không đủ để thay đổi gate gồm: một PR đang bị chặn, deadline sắp đến, nhóm không muốn viết thêm test, finding khó sửa hoặc mong muốn đạt tỷ lệ Passed cao hơn mà không có phân tích nguyên nhân.

## 4. Thay đổi ngưỡng cần bằng chứng nào?

Trước khi đổi ngưỡng, hãy thu thập dữ liệu đại diện cho codebase và các lần chạy gần đây. Không nên quyết định chỉ từ một PR hoặc một metric đơn lẻ.

### Với coverage

- Xác nhận line coverage hay branch coverage và cách tính của scanner.
- Kiểm tra report có bao phủ đủ module, test suite và commit không.
- Xem phân bố coverage giữa các module, không chỉ một tỷ lệ toàn cục.
- Xác định phần mã có thể phủ, generated code và exclusions.
- Đánh giá test có assertion kiểm tra hành vi hay chỉ chạy qua dòng mã.
- So sánh coverage mã mới với coverage toàn dự án và baseline tương ứng.

Nếu coverage giảm do report thiếu, sửa pipeline. Nếu mã mới thiếu test, bổ sung test. Chỉ cân nhắc thay ngưỡng khi dữ liệu qua nhiều lần chạy cho thấy tiêu chí hiện tại không phù hợp với mục tiêu đã thống nhất và nhóm có thể giải thích vì sao ngưỡng mới vẫn kiểm soát được rủi ro.

### Với duplication

- Xác nhận công cụ đang đo tỷ lệ, số dòng hay số khối trùng.
- Kiểm tra mẫu số, ngôn ngữ, kích thước block tối thiểu và phạm vi file.
- Xem generated code, vendor, file cấu hình và các vùng loại trừ.
- Kiểm tra finding thực tế có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp.
- Đánh giá xu hướng theo module và mã mới.

Nếu duplication tăng vì generated code bị đưa vào phân tích ngoài dự kiến, sửa phạm vi. Nếu PR sao chép logic, xử lý đoạn mã trùng. Không nâng ngưỡng chung chỉ để bỏ qua một cụm finding chưa được xác minh.

### Với complexity

- Xác định metric là cyclomatic complexity, cognitive complexity hay chỉ số khác.
- Kiểm tra ngưỡng đang áp dụng ở cấp hàm, file hay module.
- Xem phân bố và các hàm vượt ngưỡng thay vì chỉ tổng complexity.
- Đánh giá liệu logic có thực sự khó đọc, khó test hoặc thường xuyên gây regression.
- Xem xét khác biệt giữa ngôn ngữ, framework và kiểu xử lý nghiệp vụ.

Nếu ngưỡng được sao chép từ ngôn ngữ khác hoặc áp dụng ở sai cấp độ, có thể hiệu chỉnh theo bằng chứng. Nếu một hàm mới phức tạp vì trách nhiệm bị trộn lẫn, hãy xem lại thiết kế trước khi thay đổi gate.

### Với issue và severity

- Kiểm tra rule ID, mô tả, độ chính xác và false positive theo từng loại finding.
- Phân biệt issue mới với issue tồn tại từ baseline.
- Đánh giá severity, khả năng khai thác, tác động và blast radius.
- Xem tỷ lệ finding được xác nhận, false positive và finding bị bỏ sót.
- Xác định thay đổi severity là hiệu chỉnh phân loại hay thực sự thay đổi mức rủi ro được chấp nhận.

Không hạ severity cho cả rule chỉ vì một finding đơn lẻ không áp dụng. Cần xem lại điều kiện rule hoặc xử lý ngoại lệ có phạm vi hẹp.

## 5. Thử nghiệm thay đổi trước khi áp dụng

Một thay đổi gate có thể tạo tác động lớn đến nhiều repository và PR. Trước khi đưa vào chính sách bắt buộc, nên đánh giá cấu hình mới trên dữ liệu lịch sử hoặc chạy ở chế độ quan sát.

### Đánh giá hồi cứu (historical evaluation)

Chạy cấu hình mới trên một tập commit/PR đại diện đã có kết quả. So sánh:

- Số PR pass/fail trước và sau thay đổi.
- Finding nào được thêm, bỏ hoặc đổi mức độ.
- Những trường hợp gate cũ chặn nhưng gate mới cho qua.
- Những trường hợp gate mới chặn mà gate cũ cho qua.
- Tỷ lệ false positive và những rủi ro có thể bị bỏ lọt.
- Tác động khác nhau theo module, ngôn ngữ và loại thay đổi.

Đánh giá hồi cứu không chứng minh hoàn toàn kết quả tương lai, nhưng giúp phát hiện thay đổi bất ngờ trước khi áp dụng.

### Chế độ quan sát (shadow mode)

Chạy gate mới song song với gate hiện hành nhưng chưa dùng kết quả mới để chặn merge. Thu thập kết quả qua một khoảng thời gian đủ đại diện cho loại PR và tải công việc thông thường. So sánh các trường hợp bất đồng, hỏi reviewer về tính hữu ích và xác minh các cảnh báo có ảnh hưởng lớn.

### Triển khai từng bước

Với thay đổi có phạm vi lớn, có thể áp dụng theo module, repository hoặc nhóm thử nghiệm trước. Đặt tiêu chí thành công và điều kiện dừng rõ ràng. Nếu số false positive tăng mạnh, báo cáo thiếu hoặc gate mới bỏ lọt một loại finding nghiêm trọng, dừng rollout và điều tra.

```mermaid
flowchart TD
    A[Đề xuất thay đổi gate] --> B[Thu thập bằng chứng và phân tích nguyên nhân]
    B --> C[Thiết kế cấu hình mới và đánh giá rủi ro]
    C --> D[Chạy hồi cứu / shadow mode]
    D --> E{Kết quả đạt tiêu chí?}
    E -- Không --> F[Điều chỉnh đề xuất hoặc từ chối thay đổi]
    F --> B
    E -- Có --> G[Phê duyệt và version hóa]
    G --> H[Triển khai theo phạm vi đã định]
    H --> I[Theo dõi false positive, false negative và tác động]
    I --> J{Có vấn đề vượt ngưỡng?}
    J -- Có --> K[Rollback hoặc dừng rollout]
    J -- Không --> L[Hoàn tất và rà soát định kỳ]
```

## 6. Quy trình quản lý thay đổi gate

Một quy trình có thể gồm các bước sau:

1. **Mở đề xuất:** ghi gate ID, điều kiện hiện tại, lý do thay đổi và phạm vi mong muốn.
2. **Thu thập bằng chứng:** liên kết inspection run, report, finding, metric, PR hoặc sự cố có liên quan.
3. **Phân tích nguyên nhân:** xác định lỗi nằm ở mã, dữ liệu, scanner, rule, baseline hay chính sách.
4. **Đánh giá phương án:** so sánh sửa mã, sửa pipeline, điều chỉnh rule, tạo ngoại lệ hẹp hoặc thay đổi ngưỡng.
5. **Đánh giá tác động:** mô phỏng trên lịch sử hoặc shadow mode; xem ảnh hưởng đến PR, module và loại finding.
6. **Phê duyệt:** lấy ý kiến code owner, maintainer của quality profile, người phụ trách chất lượng hoặc bảo mật theo phạm vi.
7. **Version hóa:** tạo phiên bản gate mới, ghi digest, người sửa, người duyệt, ngày hiệu lực và lý do.
8. **Triển khai:** áp dụng đúng phạm vi, thông báo cách diễn giải kết quả và theo dõi rollout.
9. **Rà soát:** so sánh kết quả thực tế với tiêu chí thành công; rollback nếu phát hiện tác động ngoài dự kiến.

### Ai nên tham gia?

| Vai trò | Trách nhiệm |
|---|---|
| Người đề xuất / lập trình viên | Cung cấp PR, finding, log và mô tả vấn đề đang gặp |
| Code owner / maintainer | Xác nhận ngữ cảnh mã và tác động đến module |
| Người quản lý chất lượng | Đánh giá metric, rule, baseline và tính nhất quán của gate |
| Security owner | Tham gia khi thay đổi ảnh hưởng finding bảo mật hoặc dependency policy |
| CI/platform owner | Xác minh pipeline, trạng thái check, artifact và khả năng rollout |
| Người có quyền phê duyệt | Chấp nhận thay đổi chính sách theo phạm vi và mức rủi ro |

Với dự án nhỏ, một người có thể đảm nhiệm nhiều vai trò. Tuy nhiên, thay đổi ảnh hưởng đến rủi ro bảo mật hoặc điều kiện merge quan trọng nên được review độc lập nếu tổ chức có yêu cầu.

## 7. Phân biệt thay đổi chính sách với ngoại lệ cho một PR

Đôi khi một PR có lý do chính đáng để tiếp tục dù gate đang thất bại, chẳng hạn cần phát hành bản sửa lỗi khẩn cấp hoặc một finding được xác nhận là không áp dụng. Đây là tình huống ngoại lệ, không nhất thiết là lý do để sửa gate chung.

**Ngoại lệ theo PR** nên có:

- PR và commit cụ thể được áp dụng.
- Điều kiện gate đang thất bại và bằng chứng liên quan.
- Lý do cần tiếp tục và rủi ro còn lại.
- Biện pháp giảm thiểu hoặc kế hoạch sửa sau đó.
- Người phê duyệt và owner chịu trách nhiệm.
- Thời hạn hoặc điều kiện hết hiệu lực.
- Cách ghi nhận để lịch sử gate vẫn thể hiện điều kiện gốc đã thất bại và ngoại lệ đã được chấp nhận.

**Thay đổi gate chung** áp dụng cho các lần chạy sau trong phạm vi được chỉ định. Nó cần được review và thử nghiệm như một thay đổi chính sách, không nên thực hiện trong ngữ cảnh chỉ để mở khóa một PR.

Một ngoại lệ không được xóa dấu vết thất bại ban đầu. Dashboard có thể thể hiện `Failed – Exception Approved` hoặc trạng thái tương đương để phân biệt với `Passed`. Nếu công cụ không hỗ trợ trạng thái đó, lưu quyết định ngoại lệ riêng và liên kết với inspection run.

## 8. Ví dụ cấu hình và quản lý phiên bản

Ví dụ dưới đây minh họa cách lưu phiên bản gate và lý do thay đổi. Tên trường, cú pháp và cách áp dụng thực tế phụ thuộc công cụ CI/quality platform.

```yaml
quality_gate:
  id: backend-pr-gate
  version: 8
  scope: new_code
  effective_from: "2026-12-20T00:00:00Z"
  owner: code-quality-maintainers
  approved_by:
    - engineering-quality-owner
  change_reason: "Điều chỉnh điều kiện duplication sau khi xác nhận cách tính mới của scanner."
  evidence:
    - inspection_run: run-2026-12-10-a12b
    - evaluation_report: reports/gate-v8-shadow-evaluation.json
  conditions:
    - metric: new_critical_issues
      operator: "="
      threshold: 0
    - metric: new_line_coverage
      operator: ">="
      threshold: 80
      unit: percent
    - metric: new_duplication
      operator: "<="
      threshold: 4
      unit: percent
```

Ví dụ trên cho thấy một phiên bản có thời điểm hiệu lực, owner, người phê duyệt, lý do và report đánh giá. Ngưỡng duplication 4% chỉ là giá trị minh họa; không nên sao chép vào dự án nếu chưa có dữ liệu và quyết định phù hợp.

Khi thay đổi gate, nên giữ:

- Phiên bản trước và sau, cùng snapshot cấu hình bất biến.
- Diff chính xác của điều kiện thay đổi.
- Người tạo, người review và người phê duyệt.
- Thời điểm áp dụng và phạm vi repository/branch/module.
- Kết quả đánh giá hồi cứu hoặc shadow mode.
- Kế hoạch rollback và phiên bản trước có thể khôi phục.

Không sửa snapshot của inspection run cũ. Nếu cùng một commit được đánh giá lại bằng gate version mới, đó là một lần chạy mới với cấu hình mới; hai kết quả cần được lưu riêng để giải thích vì sao quyết định khác nhau.

## 9. Khi nào nên điều chỉnh rule, profile hay gate?

Không phải mọi vấn đề về chất lượng đều giải quyết bằng cách thay ngưỡng gate. Chọn đúng lớp cấu hình giúp thay đổi có phạm vi hẹp và giữ chính sách dễ hiểu.

| Dấu hiệu | Thành phần nên xem xét | Ví dụ hành động |
|---|---|---|
| Rule phát hiện sai hoặc mô tả không đúng mẫu vấn đề | Rule | Sửa rule hoặc cập nhật phiên bản plugin; xác minh trên mã mẫu |
| Rule đúng nhưng không phù hợp với một ngôn ngữ/module | Quality Profile | Điều chỉnh profile hoặc tham số cho đúng phạm vi |
| Một số điều kiện không phản ánh mục tiêu chất lượng hiện tại | Quality Gate | Thay đổi điều kiện/threshold sau khi đánh giá tác động |
| File sinh tự động bị phân tích như mã viết tay | Scope / exclusions | Sửa phạm vi phân tích, ghi lý do loại trừ |
| Metric thay đổi do scanner nâng cấp | Toolchain và baseline | Đánh giá lại metric, ghi mốc phiên bản và hiệu chỉnh có căn cứ |
| Một PR có lý do đặc biệt để tiếp tục | Exception workflow | Ngoại lệ có phạm vi và thời hạn; giữ nguyên gate chung |

Ví dụ, nếu một rule complexity liên tục cảnh báo sai cho mã sinh tự động, điều chỉnh phạm vi hoặc profile cho thư mục generated code có thể phù hợp hơn việc tăng ngưỡng complexity cho mọi hàm trong dự án. Nếu scanner thay đổi cách tính duplication, cần xác nhận định nghĩa mới và đánh giá lại dữ liệu trước khi sửa gate.

## 10. Theo dõi sau khi thay đổi

Sau rollout, nhóm cần xác nhận gate mới đang hoạt động như dự kiến. Theo dõi tối thiểu:

- Tỷ lệ PR pass/fail và nguyên nhân thất bại.
- Số finding mới theo loại và severity.
- Tỷ lệ false positive và finding cần review thủ công.
- Số trường hợp unknown, thiếu report hoặc CI error.
- Số ngoại lệ được yêu cầu, được duyệt và quá hạn.
- Thời gian pipeline và thời gian xử lý PR.
- Sự cố hoặc regression liên quan đến điều kiện đã thay đổi.
- Chênh lệch giữa gate cũ và gate mới trong giai đoạn quan sát.

Đặt tiêu chí thành công trước khi rollout. Ví dụ, một thay đổi rule có thể nhằm giảm false positive mà không làm tăng số finding nghiêm trọng bị bỏ sót. Một thay đổi threshold có thể nhằm duy trì mức kiểm soát tương đương sau khi scanner thay đổi định nghĩa metric. Đo đúng mục tiêu giúp biết thay đổi có hiệu quả hay chỉ làm số lượng gate pass tăng lên.

Nếu xuất hiện tác động không mong muốn, dừng rollout hoặc khôi phục phiên bản trước. Khi rollback, ghi lý do, run bị ảnh hưởng và kế hoạch xử lý tiếp theo. Không xóa lịch sử của phiên bản đã triển khai.

## 11. Những dấu hiệu cho thấy nhóm đang né Quality Gate

Các dấu hiệu sau cần được xem xét trong review quy trình:

- Ngưỡng được thay đổi ngay sau khi một PR thất bại mà không có đánh giá độc lập.
- Rule bị tắt toàn cục để xử lý một finding riêng lẻ.
- Severity bị hạ nhưng mô tả, bằng chứng hoặc rủi ro không thay đổi.
- Exclusions được thêm rộng mà không nêu lý do hoặc owner.
- CI đánh dấu pass khi report thiếu hoặc scanner không chạy.
- Ngoại lệ không có người phê duyệt, thời hạn hoặc biện pháp giảm thiểu.
- Gate version thay đổi nhưng không có release note, diff hoặc audit trail.
- Dashboard chỉ báo tỷ lệ pass mà không cho biết cấu hình đã áp dụng.

Khi thấy các dấu hiệu này, nhóm nên kiểm tra lịch sử cấu hình và các lần chạy liên quan, xác định quyết định nào đã làm thay đổi kết quả và đánh giá lại rủi ro. Mục tiêu là khôi phục tính minh bạch và độ tin cậy của gate.

## 12. Ví dụ thực tế: PR bị chặn do coverage

Một PR bổ sung nhánh tính phí giao hàng. Quality Gate yêu cầu coverage mã mới đạt tối thiểu 80%, nhưng report hợp lệ cho thấy 72%. Reviewer nhận thấy test đã bao phủ trường hợp giao hàng tiêu chuẩn nhưng bỏ qua trường hợp miễn phí và địa chỉ ngoài vùng phục vụ.

Nhóm có ba phương án được cân nhắc:

1. Hạ ngưỡng xuống 70% để PR đạt ngay.
2. Bổ sung test cho hai nhánh còn thiếu và chạy CI lại.
3. Nếu report hoặc baseline sai, sửa pipeline/cấu hình rồi tạo một inspection run mới.

Nhóm kiểm tra report và xác nhận baseline đúng, nên nguyên nhân là thiếu test. Lập trình viên bổ sung test cho các trường hợp còn thiếu. CI chạy lại trên commit mới, report được tạo đầy đủ và coverage mã mới đạt 86%. Gate giữ nguyên phiên bản và ngưỡng ban đầu, nhưng PR chuyển sang Passed vì bằng chứng đã cải thiện.

Nếu dữ liệu nhiều PR sau đó cho thấy ngưỡng 80% không phù hợp với một loại mã được sinh tự động, nhóm có thể mở đề xuất riêng để điều chỉnh phạm vi hoặc profile. Đề xuất cần được đánh giá hồi cứu và phê duyệt; không dùng sự cố của PR hiện tại làm lý do tự động nới ngưỡng chung.

## 13. Nguyên tắc thực hành

- Điều tra nguyên nhân gate thất bại trước khi thay đổi chính sách.
- Sửa mã hoặc dữ liệu khi vấn đề nằm ở mã nguồn, report, baseline hay pipeline.
- Chỉ hiệu chỉnh threshold, rule hoặc profile khi có bằng chứng rằng cấu hình hiện tại không còn phù hợp.
- Đánh giá thay đổi trên dữ liệu lịch sử hoặc shadow mode trước khi áp dụng bắt buộc.
- Ghi rõ phạm vi, lý do, rủi ro, owner, người phê duyệt, phiên bản và thời điểm hiệu lực.
- Phân biệt ngoại lệ cho một PR với thay đổi gate chung; giữ dấu vết điều kiện ban đầu.
- Theo dõi false positive, false negative, trạng thái thiếu dữ liệu và tác động vận hành sau rollout.
- Có kế hoạch rollback và không sửa kết quả lịch sử để làm đẹp báo cáo.

Một Quality Gate đáng tin cậy có thể thay đổi, nhưng mỗi thay đổi phải làm chính sách phù hợp hơn với rủi ro và bằng chứng. Khi nhóm xử lý nguyên nhân trước, thử nghiệm thay đổi có kiểm soát và lưu lại quyết định, gate sẽ tiếp tục bảo vệ chất lượng thay vì trở thành một bước hình thức để vượt qua.
