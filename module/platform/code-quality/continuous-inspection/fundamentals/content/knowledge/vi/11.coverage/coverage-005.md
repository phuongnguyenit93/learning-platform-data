# Độ bao phủ trên mã mới và trên toàn dự án

Độ bao phủ kiểm thử (test coverage) là một chỉ số cho biết phần nào của mã nguồn đã được thực thi trong một lần chạy kiểm thử. Trong đánh giá chất lượng mã liên tục, nhóm thường theo dõi cả **coverage trên mã mới** và **coverage trên toàn dự án**. Hai số liệu trả lời hai câu hỏi khác nhau: thay đổi hiện tại đã được kiểm tra tới đâu, và codebase nói chung đang có mức bao phủ như thế nào.

Phân biệt hai phạm vi này giúp nhóm cải thiện chất lượng theo từng pull request (PR) mà không cần yêu cầu mọi thay đổi phải khắc phục ngay toàn bộ khoảng trống kiểm thử lịch sử. Tuy nhiên, coverage chỉ là bằng chứng về việc mã đã được chạy theo một tiêu chí đo cụ thể. Nó không chứng minh các assertion kiểm tra đúng kết quả, không xác nhận yêu cầu nghiệp vụ đã đầy đủ và không đảm bảo chương trình không còn lỗi.

## 1. Coverage đo điều gì?

**Test coverage** là tỷ lệ các phần tử mã có thể đo được đã được thực thi trong quá trình chạy một tập kiểm thử. Công cụ thường dùng instrumentation hoặc phân tích dữ liệu thực thi để xác định dòng, câu lệnh, nhánh hay hàm nào đã được chạy.

Tùy công cụ và ngôn ngữ, báo cáo có thể bao gồm:

- **Line coverage (độ bao phủ dòng):** tỷ lệ các dòng mã có thể đo đã được thực thi ít nhất một lần.
- **Statement coverage (độ bao phủ câu lệnh):** tỷ lệ câu lệnh có thể đo đã được thực thi.
- **Branch coverage (độ bao phủ nhánh):** tỷ lệ các nhánh quyết định có thể đo đã được thực thi, chẳng hạn cả nhánh đúng và sai của điều kiện.
- **Condition coverage (độ bao phủ điều kiện):** tỷ lệ các biểu thức điều kiện con đã nhận các giá trị cần thiết theo định nghĩa của công cụ.
- **Function/method coverage (độ bao phủ hàm/phương thức):** tỷ lệ hàm hoặc phương thức có thể đo đã được gọi.

Các công cụ không nhất thiết hỗ trợ mọi loại coverage hoặc định nghĩa chúng giống nhau. Khi đọc báo cáo, cần xem metric cụ thể, loại ngôn ngữ và quy tắc instrumentation của công cụ.

### Công thức cơ bản

Với một loại coverage cụ thể, tỷ lệ thường được tính theo công thức:

\[
\text{Coverage} = \frac{\text{Số phần tử đã được thực thi}}{\text{Tổng số phần tử có thể đo}} \times 100\%
\]

Ví dụ, nếu có 80 dòng mã có thể đo và 68 dòng đã được thực thi, line coverage là:

\[
\frac{68}{80} \times 100\% = 85\%
\]

Mẫu số phụ thuộc vào công cụ và cấu hình loại trừ. Dòng comment, dòng trống, mã sinh tự động hoặc một số cấu trúc đặc biệt có thể không thuộc phạm vi đo. Do đó, hai báo cáo chỉ có thể so sánh trực tiếp khi phạm vi và cách đo tương đương.

## 2. Coverage trên toàn dự án

**Coverage toàn dự án (overall/project coverage)** phản ánh tỷ lệ bao phủ của toàn bộ mã thuộc phạm vi phân tích được cấu hình cho dự án tại một revision hoặc lần chạy cụ thể.

Chỉ số này hữu ích để:

- Quan sát mức độ kiểm thử tổng thể của codebase.
- Xác định module hoặc khu vực còn nhiều mã chưa được thực thi.
- Theo dõi xu hướng coverage qua các phiên bản phát hành.
- Đánh giá tác động tích lũy của hoạt động bổ sung và cải thiện kiểm thử.
- Lập kế hoạch xử lý các khu vực quan trọng có coverage thấp.

Coverage toàn dự án có thể bị ảnh hưởng bởi lịch sử codebase. Một hệ thống lâu năm có thể chứa nhiều module ít được kiểm thử, mã tích hợp với hệ thống ngoài hoặc nhánh xử lý khó tái hiện. Vì vậy, coverage tổng thể thường thay đổi chậm và không nhất thiết phản ánh riêng chất lượng của PR mới nhất.

### Ví dụ về coverage toàn dự án

Giả sử một dịch vụ có 10.000 dòng mã có thể đo, trong đó 7.200 dòng đã được thực thi trong bộ kiểm thử hiện tại:

\[
\text{Overall line coverage} = \frac{7.200}{10.000} \times 100\% = 72\%
\]

Kết quả 72% cho biết có một phần đáng kể mã chưa được thực thi. Để quyết định cải thiện ở đâu, nhóm cần xem coverage theo package/module, mức độ quan trọng nghiệp vụ, tần suất thay đổi và các nhánh xử lý rủi ro. Một module xử lý thanh toán có coverage thấp có thể cần ưu tiên hơn một module chỉ chứa adapter ít thay đổi.

## 3. Coverage trên mã mới

**New-code coverage (coverage trên mã mới)** đo mức độ các dòng, câu lệnh hoặc nhánh thuộc phạm vi mã mới được thực thi trong bộ kiểm thử tương ứng. Phạm vi mã mới có thể được xác định theo diff của PR, merge base với nhánh đích, baseline của dự án hoặc quy tắc new-code mà nền tảng chất lượng hỗ trợ.

Chỉ số này hữu ích vì nó tập trung vào thay đổi hiện tại. Nhóm có thể yêu cầu tác giả bổ sung kiểm thử cho logic mới mà không buộc mọi PR phải nâng coverage của toàn bộ codebase legacy.

Ví dụ, một PR bổ sung 100 dòng mã có thể đo được, trong đó 92 dòng được thực thi:

\[
\text{New-code line coverage} = \frac{92}{100} \times 100\% = 92\%
\]

Kết quả 92% cho biết phần lớn dòng mã mới đã được chạy. Nhóm vẫn cần xem những dòng chưa chạy thuộc trường hợp lỗi, nhánh biên hay mã không thể tiếp cận; đồng thời kiểm tra assertion có xác minh hành vi mong đợi hay không.

### Phạm vi new code phụ thuộc baseline

Để tính coverage trên mã mới, nền tảng cần xác định đâu là mã mới. Một số cách xác định thường gặp:

- So sánh nhánh nguồn với merge base của nhánh đích trong PR.
- So sánh với một revision hoặc tag đã chọn.
- Dùng mốc thời gian bắt đầu theo dõi mã mới.
- Dùng lần phân tích trước hoặc một baseline được quản lý cho nhánh.

Nếu baseline hoặc nhánh đích sai, phạm vi dòng mới có thể bị thiếu hoặc bị tính thừa. Ví dụ, nếu CI phân tích PR hướng tới `release/2.x` nhưng scanner lại so sánh với `main`, tập dòng được xem là mới có thể không trùng với diff thực tế của PR.

Khi xem new-code coverage, hãy xác minh:

1. Đúng source branch và target branch.
2. Đúng commit SHA đang được build và phân tích.
3. Git history đủ để xác định merge base nếu phương pháp yêu cầu.
4. Baseline được cấu hình nhất quán giữa scanner và nền tảng.
5. Coverage report được tạo từ cùng revision với mã đang phân tích.

## 4. So sánh coverage trên mã mới và toàn dự án

| Tiêu chí | Coverage trên mã mới | Coverage toàn dự án |
|---|---|---|
| Phạm vi | Dòng/câu lệnh/nhánh thuộc thay đổi theo baseline | Toàn bộ mã trong phạm vi dự án được cấu hình |
| Câu hỏi chính | Thay đổi hiện tại đã được kiểm thử tới đâu? | Codebase nói chung đang được kiểm thử tới đâu? |
| Thời gian phản hồi | Thường thay đổi theo từng PR hoặc commit | Thay đổi theo tích lũy của nhiều lần phát triển |
| Giá trị trong CI | Giúp ngăn giảm chất lượng kiểm thử ở mã mới | Theo dõi sức khỏe kiểm thử tổng thể và nợ kiểm thử |
| Điểm cần lưu ý | Phụ thuộc diff, merge base và định nghĩa new code | Có thể bị ảnh hưởng bởi lượng mã legacy chưa được kiểm thử |
| Cách cải thiện | Bổ sung test cho logic mới và trường hợp biên | Lập kế hoạch theo module, rủi ro và tần suất thay đổi |

Hai chỉ số bổ sung cho nhau. Chỉ theo dõi coverage toàn dự án có thể khiến một PR mới không được chú ý nếu tỷ lệ tổng thể gần như không đổi. Chỉ theo dõi coverage mã mới lại có thể khiến nhóm bỏ qua một module legacy quan trọng đang có coverage rất thấp. Một dashboard chất lượng nên hiển thị cả hai phạm vi và giải thích baseline tương ứng.

### Ví dụ: mã mới tốt hơn mức tổng thể

Giả sử trước khi hợp nhất PR, dự án có các số liệu:

| Phạm vi | Dòng có thể đo | Dòng đã chạy | Coverage |
|---|---:|---:|---:|
| Toàn dự án trước PR | 10.000 | 7.200 | 72% |
| Mã mới trong PR | 100 | 92 | 92% |

PR có coverage mã mới 92%, trong khi coverage toàn dự án là 72%. Điều này cho thấy tác giả đã kiểm thử phần thay đổi tốt hơn mức bao phủ tổng thể hiện tại. Tuy nhiên, không thể suy ra rằng toàn bộ dự án đã đạt chất lượng kiểm thử cao; phần mã cũ vẫn cần kế hoạch cải thiện riêng.

Nếu 100 dòng mới được thêm vào mà 92 dòng được thực thi, overall coverage sau PR sẽ phụ thuộc vào tổng số dòng có thể đo và các dòng cũ đã chạy. Chỉ số tổng thể có thể tăng nhẹ, giữ nguyên hoặc thậm chí giảm nếu phạm vi mã được bổ sung nhiều hơn tỷ lệ bao phủ hiện tại. Vì vậy, không nên dùng biến động overall coverage đơn lẻ để đánh giá PR.

## 5. Đọc các loại coverage trong báo cáo

Line coverage dễ hiểu nhưng không cho biết tất cả đường đi logic đã được kiểm tra. Ví dụ:

```javascript
function canWithdraw(balance, amount) {
  if (amount > 0 && amount <= balance) {
    return true;
  }
  return false;
}
```

Một bài test chỉ gọi `canWithdraw(500, 100)` có thể thực thi các dòng trong hàm và tạo line coverage cao. Nhưng các trường hợp `amount` bằng 0, âm hoặc lớn hơn số dư có thể chưa được kiểm tra.

Branch coverage xem xét các kết quả của nhánh quyết định. Với ví dụ trên, cần kiểm tra cả trường hợp điều kiện đúng và sai. Condition coverage có thể yêu cầu kiểm tra riêng các điều kiện con `amount > 0` và `amount <= balance` theo cách công cụ định nghĩa.

### Bảng so sánh metric

| Metric | Đo lường | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Line coverage | Dòng mã được thực thi | Dễ đọc và thường được hỗ trợ rộng | Không chứng minh mọi nhánh đã chạy |
| Statement coverage | Câu lệnh được thực thi | Phản ánh việc thực thi câu lệnh | Một câu lệnh có thể chạy mà điều kiện logic chưa được kiểm tra đầy đủ |
| Branch coverage | Các nhánh quyết định được thực thi | Hữu ích với logic điều kiện | Không nhất thiết kiểm tra mọi tổ hợp điều kiện |
| Condition coverage | Giá trị của từng điều kiện con | Hữu ích với biểu thức phức hợp | Có thể khác nhau theo công cụ và không thay thế kiểm thử tổ hợp |
| Function coverage | Hàm/phương thức được gọi | Cho biết các đơn vị hành vi đã được chạm tới | Hàm được gọi không có nghĩa kết quả đã được xác minh |

Khi dự án dùng coverage làm điều kiện quality gate, cần thống nhất metric nào được dùng. Một ngưỡng line coverage không tương đương với cùng con số branch coverage.

## 6. Coverage không đồng nghĩa với chất lượng kiểm thử

Coverage trả lời câu hỏi “mã nào đã được thực thi?”, không trực tiếp trả lời “bài kiểm thử có phát hiện lỗi hay không?”. Một test có thể gọi hàm và làm tăng coverage nhưng không kiểm tra kết quả.

Ví dụ:

```javascript
test("can withdraw", () => {
  canWithdraw(500, 100);
});
```

Bài test trên gọi hàm nhưng không có assertion. Nếu hàm luôn trả về `false`, bài test vẫn có thể pass và coverage vẫn tăng.

Một bài test có assertion rõ ràng hơn:

```javascript
test("allows a valid withdrawal", () => {
  expect(canWithdraw(500, 100)).toBe(true);
});

test("rejects an amount greater than balance", () => {
  expect(canWithdraw(500, 700)).toBe(false);
});

test("rejects a non-positive amount", () => {
  expect(canWithdraw(500, 0)).toBe(false);
});
```

Những test này kiểm tra một số kết quả cụ thể và các trường hợp biên. Để đánh giá chất lượng kiểm thử sâu hơn, nhóm có thể xem xét mutation testing, thiết kế dữ liệu kiểm thử, assertion, kiểm thử thuộc tính và kiểm thử tích hợp.

### Các giới hạn cần nhớ

- Coverage cao không chứng minh tất cả yêu cầu nghiệp vụ đã được kiểm tra.
- Coverage cao không đảm bảo test có assertion đủ mạnh.
- Coverage thấp không tự động chứng minh mã có lỗi; có thể có mã xử lý đặc biệt hoặc khó mô phỏng.
- Coverage không đo trực tiếp khả năng phát hiện lỗi của bộ kiểm thử.
- Một số nhánh có thể khó hoặc không thể đạt trong môi trường kiểm thử thông thường; cần đánh giá lý do và rủi ro.
- Kết quả phụ thuộc vào instrumentation, compiler, framework, cấu hình loại trừ và phiên bản công cụ.

## 7. Tạo và nhập coverage report trong CI

Coverage thường được tạo bởi công cụ kiểm thử hoặc công cụ đo coverage, sau đó được scanner hoặc bộ thu báo cáo nhập vào nền tảng chất lượng. Analyzer không nhất thiết tự chạy test hay tự đo coverage.

Một luồng tham khảo:

```mermaid
flowchart TD
    A[Checkout commit SHA] --> B[Build ứng dụng]
    B --> C[Chạy unit/integration tests]
    C --> D[Coverage tool thu dữ liệu thực thi]
    D --> E[Tạo coverage report]
    E --> F[Scanner đọc report và metadata SCM]
    F --> G[Nền tảng liên kết report với đúng revision]
    G --> H[Tính overall và new-code coverage]
    H --> I[Đánh giá quality gate]
    I --> J[Trả trạng thái về CI/PR]
```

Các bước cần được cấu hình nhất quán:

1. Checkout đúng commit đang được kiểm tra.
2. Build bằng cấu hình tương ứng với mã nguồn.
3. Chạy các bộ test tạo coverage data.
4. Sinh báo cáo ở định dạng mà nền tảng hỗ trợ.
5. Lưu báo cáo thành artifact nếu test và scanner chạy ở các job khác nhau.
6. Cấu hình scanner hoặc collector đọc đúng đường dẫn báo cáo.
7. Xác nhận đường dẫn tệp trong báo cáo khớp với source root mà analyzer nhận diện.
8. Gắn coverage report với cùng commit SHA, branch và PR.
9. Kiểm tra log nhập báo cáo và số liệu hiển thị trên nền tảng.

### Ví dụ pipeline khái quát

```yaml
stages:
  - build
  - test
  - analyze

build:
  stage: build
  script:
    - ./build-command

test:
  stage: test
  script:
    - ./test-command-with-coverage
  artifacts:
    paths:
      - build/reports/coverage.xml

analyze:
  stage: analyze
  script:
    - ./quality-scanner
  needs:
    - test
```

Đây là cấu trúc minh họa, không phải cú pháp dùng chung cho mọi CI. Lệnh test, vị trí report và cách truyền artifact cần thay bằng công cụ thực tế của dự án. Nếu test và scanner chạy trong cùng job, có thể không cần bước truyền artifact riêng; nếu chạy tách job, phải bảo đảm scanner nhận đúng tệp được tạo từ cùng revision.

## 8. Các lỗi thường gặp khi thu thập coverage

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Coverage bằng 0% | Report không được tạo, sai đường dẫn hoặc không có dữ liệu thực thi | Kiểm tra log test, tệp report và cấu hình scanner |
| Coverage không xuất hiện | Định dạng report không được hỗ trợ hoặc chưa khai báo import path | Kiểm tra schema, phiên bản plugin và log nhập report |
| Coverage thấp bất thường | Thiếu test job, thiếu module hoặc source path không khớp | Kiểm tra phạm vi test, source root và file được loại trừ |
| Coverage mã mới bằng 0 nhưng overall có số liệu | Baseline/diff không nhận diện mã mới hoặc report không khớp revision | Kiểm tra target branch, merge base, commit SHA và SCM metadata |
| Coverage tăng đột ngột | Thay đổi phạm vi, loại trừ, công cụ hoặc baseline | So sánh cấu hình và phiên bản giữa hai lần chạy |
| Một số tệp không có coverage | Đường dẫn trong report khác đường dẫn analyzer hoặc tệp không được instrument | Kiểm tra path mapping, source root và cấu hình compiler |
| Kết quả khác giữa máy local và CI | Khác phiên bản runtime, test command hoặc biến môi trường | Dùng cùng lockfile, lệnh test và cấu hình công cụ |

Một báo cáo thiếu không nên được hiểu là coverage 0% hoặc coverage 100%. Cần phân biệt rõ: report hợp lệ có số liệu; report hợp lệ nhưng không có phần tử đo; report không được tạo; report không đọc được; và report không khớp revision.

## 9. Dùng coverage trong quality gate

Quality gate có thể đặt điều kiện cho coverage toàn dự án hoặc coverage trên mã mới. Nhiều nhóm chọn ưu tiên coverage mã mới để ngăn thay đổi tiếp tục làm tăng nợ kiểm thử.

Ví dụ ngưỡng minh họa:

| Điều kiện | Ngưỡng minh họa | Ý nghĩa |
|---|---:|---|
| New-code line coverage | Tối thiểu 80% | Phần mã mới cần có mức bao phủ cơ bản |
| Overall line coverage | Không giảm so với baseline | Tránh làm suy giảm xu hướng toàn dự án |
| New-code branch coverage | Tối thiểu 70% | Khuyến khích kiểm tra cả kết quả nhánh |

Các con số trên chỉ là ví dụ, không phải chuẩn chung. Ngưỡng cần dựa trên dữ liệu hiện tại, ngôn ngữ, khả năng đo, loại ứng dụng và mức rủi ro. Với dự án legacy có overall coverage thấp, có thể bắt đầu bằng yêu cầu không giảm coverage tổng thể và đặt ngưỡng cao hơn cho mã mới.

### Tránh tối ưu coverage một cách máy móc

Nếu chỉ tập trung vào một ngưỡng phần trăm, nhóm có thể thêm test hời hợt để chạy qua mã mà không kiểm tra hành vi. Để gate có ý nghĩa, nên kết hợp:

- Coverage trên mã mới.
- Assertion và chất lượng dữ liệu kiểm thử.
- Kiểm thử các nhánh điều kiện và trường hợp biên.
- Các test hồi quy cho hành vi quan trọng.
- Finding từ phân tích tĩnh và review thủ công.

Gate cần phản ánh mức chất lượng tối thiểu có ý nghĩa với dự án. Không nên hạ ngưỡng chỉ để một PR đạt; nếu ngưỡng không phù hợp, hãy điều chỉnh qua quy trình quản trị có bằng chứng.

## 10. Xử lý mã cũ có coverage thấp

Coverage toàn dự án thường bị ảnh hưởng bởi các module legacy. Nhóm có thể cải thiện theo từng giai đoạn:

1. Chia coverage theo module/package để xác định vùng thấp.
2. Xếp hạng theo rủi ro nghiệp vụ, mức độ nhạy cảm dữ liệu và tần suất thay đổi.
3. Khi sửa một module cũ, bổ sung test cho hành vi đang thay đổi và các đường đi quan trọng liên quan.
4. Thiết lập regression test trước khi tái cấu trúc các phần phức tạp.
5. Theo dõi coverage sau mỗi lần thay đổi và ghi nhận baseline.
6. Ưu tiên test cho mã có complexity cao, duplication lớn hoặc thường xuyên phát sinh lỗi.

Không nhất thiết phải nâng coverage mọi module lên cùng một mức trong một đợt. Một module ít thay đổi và ít rủi ro có thể có chiến lược khác module xử lý giao dịch hoặc quyền truy cập. Điều quan trọng là có lý do ưu tiên rõ ràng và không để phần mã quan trọng bị bỏ quên.

## 11. Những sai lầm thường gặp khi diễn giải coverage

| Sai lầm | Vì sao không chính xác | Cách hiểu phù hợp |
|---|---|---|
| Coverage 100% nghĩa là không có bug | Test có thể chạy mọi dòng nhưng assertion sai hoặc thiếu | Đọc cùng kết quả test, assertion và yêu cầu |
| Coverage toàn dự án đủ để đánh giá PR | Tỷ lệ tổng thể có thể che khuất thay đổi mới chưa được kiểm thử | Theo dõi riêng new-code coverage |
| New-code coverage cao nghĩa là codebase tốt | Mã cũ có thể vẫn có nhiều khoảng trống kiểm thử | Xem cả hai phạm vi và xu hướng |
| Line coverage thay thế branch coverage | Dòng có thể chạy mà một số nhánh chưa được kiểm tra | Chọn metric phù hợp với logic và rủi ro |
| Report thiếu được xem là 0% | Có thể do lỗi pipeline hoặc import | Phân biệt dữ liệu bằng 0 với thiếu dữ liệu |
| So sánh phần trăm giữa hai công cụ là luôn hợp lệ | Phạm vi và cách đếm có thể khác nhau | So sánh cùng công cụ, cấu hình và revision |
| Càng nhiều test thì coverage càng có ý nghĩa | Test trùng lặp hoặc thiếu assertion không tăng chất lượng tương ứng | Đánh giá chất lượng test và giá trị của từng trường hợp |

## 12. Checklist review coverage cho một PR

- [ ] Coverage report được tạo từ đúng commit SHA đang được phân tích.
- [ ] CI chạy đầy đủ các test job bắt buộc và lưu artifact nếu cần.
- [ ] Scanner/collector đọc đúng định dạng và đường dẫn báo cáo.
- [ ] Source root, test path và quy tắc loại trừ được cấu hình nhất quán.
- [ ] New-code coverage dùng đúng nhánh đích, merge base hoặc baseline đã thống nhất.
- [ ] Báo cáo phân biệt line, statement, branch hoặc metric đang được sử dụng.
- [ ] Các dòng/nhánh chưa được chạy đã được xem xét theo logic và mức rủi ro.
- [ ] Test có assertion xác minh kết quả mong đợi, không chỉ gọi hàm.
- [ ] Coverage toàn dự án được theo dõi riêng để quản lý nợ kiểm thử cũ.
- [ ] Gate không coi report thiếu hoặc lỗi nhập báo cáo là kết quả đạt.
- [ ] Ngưỡng quality gate dựa trên dữ liệu dự án và được quản lý có kiểm soát.

## Kết luận

Coverage trên mã mới cho biết thay đổi hiện tại được thực thi tới đâu trong các bài kiểm thử; coverage toàn dự án phản ánh mức bao phủ của codebase trong phạm vi phân tích. Hai chỉ số bổ sung cho nhau: một chỉ số giúp bảo vệ chất lượng của từng PR, chỉ số còn lại hỗ trợ quản lý nợ kiểm thử và xu hướng dài hạn. Để kết quả đáng tin cậy, nhóm cần hiểu loại coverage đang đo, giữ baseline nhất quán, tạo và nhập report từ đúng revision, đồng thời đánh giá assertion và trường hợp biên. Khi được kết hợp với phân tích tĩnh, review và quality gate, coverage trở thành bằng chứng hữu ích để cải thiện kiểm thử dựa trên rủi ro thực tế.
