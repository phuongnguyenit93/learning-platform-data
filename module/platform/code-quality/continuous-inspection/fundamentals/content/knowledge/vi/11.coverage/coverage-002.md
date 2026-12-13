# Phân biệt line coverage, branch coverage và instruction coverage

Một báo cáo test có thể cho thấy coverage đạt 90%, nhưng con số đó chưa nói rõ nhóm đã kiểm tra những gì. Có thể 90% số dòng mã đã được thực thi trong test, trong khi nhiều nhánh điều kiện chưa từng chạy. Cũng có thể phần lớn lệnh ở mức bytecode đã được thực thi nhưng một đường xử lý lỗi quan trọng vẫn chưa được kiểm tra. Muốn diễn giải coverage đúng, cần biết công cụ đang đo đơn vị nào.

Ba loại coverage thường gặp là **line coverage**, **branch coverage** và **instruction coverage**. Chúng nhìn mã ở các mức khác nhau: dòng mã nguồn, kết quả rẽ nhánh và lệnh thực thi ở mức thấp hơn. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, giúp bạn đọc ba chỉ số, hiểu giới hạn của từng loại và sử dụng chúng trong continuous inspection, pull request (PR) và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích line coverage, branch coverage và instruction coverage.
- Tính coverage từ số đơn vị đã thực thi và tổng số đơn vị có thể thực thi.
- Hiểu vì sao một dòng được đánh dấu đã chạy nhưng các nhánh bên trong vẫn có thể chưa được kiểm tra.
- Phân biệt branch coverage với condition coverage và kiểm thử mọi đường đi.
- Đọc instruction coverage theo cách công cụ tạo và đo bytecode hoặc lệnh thực thi.
- Chọn metric phù hợp với mục tiêu kiểm thử và rủi ro của module.
- Xác minh report, phạm vi đo và baseline trước khi đưa coverage vào quality gate.

## 2. Coverage đo điều gì?

Code coverage là phép đo phần mã được thực thi khi chạy một tập test. Công cụ thường instrument chương trình hoặc dùng dữ liệu runtime để ghi nhận đơn vị mã nào đã được thực thi. Sau đó, công cụ so sánh số đơn vị được thực thi với tổng số đơn vị nằm trong phạm vi đo.

Coverage trả lời câu hỏi: **Test đã thực thi phần nào của mã?** Nó không tự trả lời:

- Test có kiểm tra kết quả đúng hay không.
- Test có phát hiện được lỗi nếu logic bị thay đổi hay không.
- Các trường hợp biên, dữ liệu không hợp lệ và lỗi phụ thuộc đã được kiểm tra chưa.
- Hành vi trong production có giống môi trường test không.
- Các yêu cầu nghiệp vụ và bảo mật đã được bao phủ đầy đủ chưa.

Một test có thể gọi một hàm và đi qua tất cả dòng mã nhưng không có assertion. Khi đó coverage có thể cao trong khi test không xác minh hành vi. Vì vậy, coverage là bằng chứng về mức độ thực thi, cần kết hợp với assertion, chất lượng test, review và rủi ro nghiệp vụ.

### Công thức tổng quát

Với từng loại coverage:

\[
\text{Coverage} = \frac{\text{Số đơn vị đã thực thi}}{\text{Tổng số đơn vị có thể thực thi}} \times 100\%
\]

Điểm khác nhau nằm ở “đơn vị” được đếm. Line coverage đếm dòng có thể thực thi; branch coverage đếm các kết quả rẽ nhánh; instruction coverage đếm các lệnh mà công cụ định nghĩa ở mức thực thi, thường là bytecode hoặc lệnh máy tùy công cụ.

## 3. Line coverage – độ bao phủ dòng mã

Line coverage đo tỷ lệ các dòng mã nguồn có thể thực thi đã được chạy ít nhất một lần trong tập test.

\[
\text{Line coverage} = \frac{\text{Số dòng có thể thực thi đã chạy}}{\text{Tổng số dòng có thể thực thi}} \times 100\%
\]

Ví dụ:

```java
int shippingFee(boolean member, int subtotal) {
    if (member && subtotal >= 5000) {
        return 0;
    }
    return 300;
}
```

Giả sử tập test chỉ gọi hàm với `member = true` và `subtotal = 6000`. Đường chạy thực thi dòng điều kiện và dòng `return 0`; dòng `return 300` chưa được chạy. Nếu công cụ tính ba dòng thực thi trong thân hàm như mẫu số, line coverage minh họa là 2/3, tương đương khoảng 66,7%.

### Ưu điểm

- Dễ hiểu với developer vì report có thể đánh dấu trực tiếp dòng đã chạy hoặc chưa chạy.
- Giúp tìm vùng mã hoàn toàn chưa có test.
- Thường dễ theo dõi theo file, module và phần mã mới.
- Hữu ích khi bắt đầu xây dựng thói quen đo coverage.

### Giới hạn

- Một dòng có thể chứa nhiều biểu thức hoặc nhiều điều kiện; chỉ cần dòng được thực thi thì line coverage có thể đánh dấu dòng đó là covered.
- Dòng điều kiện có thể chạy nhưng chỉ một kết quả đúng hoặc sai được kiểm tra.
- Một dòng có thể chứa nhiều câu lệnh; line coverage không nhất thiết cho biết từng câu lệnh đã chạy.
- Report phụ thuộc source mapping, debug information và cách công cụ xác định dòng có thể thực thi.

Ví dụ, dòng `if (member && subtotal >= 5000)` có thể được thực thi khi `member` là `false`. Khi đó, biểu thức `subtotal >= 5000` có thể bị bỏ qua do short-circuit. Line coverage vẫn ghi nhận dòng điều kiện đã chạy, nhưng chưa chứng minh cả hai toán hạng đã được đánh giá.

## 4. Branch coverage – độ bao phủ nhánh

Branch coverage đo tỷ lệ các kết quả rẽ nhánh có thể xảy ra đã được thực thi. Với một câu lệnh `if` đơn giản, thường có ít nhất hai kết quả: điều kiện đúng và điều kiện sai. Với `switch`, các nhánh tương ứng với những lựa chọn mà công cụ nhận diện. Với biểu thức logic ngắn mạch, cách công cụ đếm các nhánh có thể phụ thuộc vào bytecode và định nghĩa metric.

\[
\text{Branch coverage} = \frac{\text{Số kết quả nhánh đã thực thi}}{\text{Tổng số kết quả nhánh có thể thực thi}} \times 100\%
\]

Với ví dụ tính phí ở trên, câu lệnh `if` có hai kết quả ở mức điều kiện tổng thể:

- True: khách hàng là thành viên và subtotal đạt ngưỡng; phí bằng 0.
- False: điều kiện tổng thể không đúng; phí bằng 300.

Nếu test chỉ chạy nhánh true, branch coverage của điều kiện tổng thể là 1/2, tức 50%. Dù dòng điều kiện đã được thực thi, nhánh false vẫn chưa được kiểm tra.

### Vì sao branch coverage bổ sung cho line coverage?

Line coverage cho biết dòng điều kiện đã chạy. Branch coverage cho biết các kết quả rẽ nhánh đã được đi qua. Với mã có nhiều điều kiện, branch coverage thường chỉ ra khoảng trống mà line coverage không thể hiện.

Ví dụ, thêm test với `member = false` sẽ thực thi nhánh false của điều kiện tổng thể. Tuy nhiên, do toán tử `&&` đánh giá ngắn mạch, vế `subtotal >= 5000` không được đánh giá trong lần chạy đó. Nếu muốn kiểm tra trường hợp thành viên nhưng subtotal dưới ngưỡng, cần thêm test `member = true` và `subtotal = 3000`. Tùy cách analyzer đếm bytecode branches, trường hợp này có thể làm lộ thêm một nhánh chưa được bao phủ.

### Giới hạn của branch coverage

- Branch coverage không đồng nghĩa với việc kiểm tra mọi tổ hợp đầu vào.
- Nó không nhất thiết yêu cầu mọi điều kiện con trong biểu thức logic có cả kết quả true và false.
- Nó không bao phủ mọi đường đi có thể có qua nhiều câu lệnh điều kiện và vòng lặp.
- Với nhiều nhánh, số đường đi có thể tăng rất nhanh; một số đường đi còn không thể xảy ra.
- Các nhánh được tính có thể khác nhau giữa công cụ do cách phân tích source hoặc bytecode.

Branch coverage thường mạnh hơn line coverage trong việc phát hiện nhánh chưa chạy, nhưng vẫn không chứng minh test đã kiểm tra đúng kết quả ở mỗi nhánh.

## 5. Instruction coverage – độ bao phủ lệnh thực thi

Instruction coverage đo tỷ lệ các lệnh thực thi mà công cụ theo dõi đã được chạy. Đơn vị đo phụ thuộc nền tảng và công cụ. Với một số công cụ Java, instruction coverage được tính trên các lệnh bytecode được tạo ra sau khi biên dịch. Với công cụ khác, đơn vị có thể là instruction hoặc operation ở một mức biểu diễn khác.

\[
\text{Instruction coverage} = \frac{\text{Số lệnh có thể thực thi đã chạy}}{\text{Tổng số lệnh có thể thực thi}} \times 100\%
\]

Instruction coverage thường chi tiết hơn line coverage vì một dòng nguồn có thể được biên dịch thành nhiều lệnh. Một dòng đã chạy không có nghĩa mọi lệnh tương ứng đã chạy. Ví dụ, biểu thức logic ngắn mạch có thể tạo ra các lệnh rẽ nhánh; test đi theo một đường sẽ không thực thi các lệnh chỉ thuộc đường còn lại.

### Ưu điểm

- Có thể cho thấy khoảng trống thực thi bên trong một dòng nguồn.
- Hữu ích khi công cụ đo ở mức bytecode hoặc mức thực thi có khả năng phân biệt các thao tác nhỏ.
- Có thể cung cấp góc nhìn chi tiết hơn khi phân tích những đoạn code phức tạp.

### Giới hạn

- Khó diễn giải trực tiếp hơn line coverage vì developer phải liên hệ lệnh thực thi với source code.
- Kết quả phụ thuộc compiler, tối ưu hóa, bytecode, runtime và phiên bản công cụ.
- Một thay đổi compiler có thể làm số lượng lệnh thay đổi dù source code không đổi.
- Instruction coverage không thay thế branch coverage; công cụ có thể báo cáo cả hai vì chúng trả lời câu hỏi khác nhau.
- Không thể so sánh trực tiếp tỷ lệ từ hai analyzer nếu định nghĩa instruction khác nhau.

Khi đọc báo cáo, hãy xem tài liệu của công cụ để biết “instruction” được định nghĩa ở mức nào, cách tính lệnh không thể thực thi và cách xử lý code được compiler sinh ra.

## 6. So sánh ba loại coverage

| Tiêu chí | Line coverage | Branch coverage | Instruction coverage |
|---|---|---|---|
| Đơn vị đo | Dòng mã nguồn có thể thực thi. | Kết quả rẽ nhánh có thể thực thi. | Lệnh thực thi theo định nghĩa của công cụ, thường ở mức bytecode hoặc thấp hơn. |
| Câu hỏi | Dòng nào đã chạy? | Những kết quả rẽ nhánh nào đã chạy? | Những lệnh thực thi nào đã chạy? |
| Điểm mạnh | Dễ hiểu, dễ định vị vùng chưa chạy. | Cho thấy nhánh true/false hoặc nhánh switch còn thiếu. | Chi tiết hơn dòng nguồn khi một dòng tạo nhiều lệnh. |
| Điểm mù | Không thể hiện đầy đủ nhánh hoặc câu lệnh trong cùng dòng. | Không bao phủ mọi tổ hợp điều kiện hoặc mọi đường đi. | Khó liên hệ với ý nghĩa nghiệp vụ; phụ thuộc compiler và tool. |
| Dùng khi | Muốn có chỉ báo dễ hiểu về vùng mã được thực thi. | Muốn kiểm tra các kết quả điều khiển quan trọng. | Cần góc nhìn chi tiết ở mức lệnh mà công cụ hỗ trợ. |

Không có quy tắc rằng instruction coverage luôn phải cao hơn branch coverage hoặc line coverage. Các mẫu số khác nhau, nên tỷ lệ có thể cao thấp khác nhau tùy chương trình và công cụ. Hãy so sánh cùng loại metric, cùng phiên bản công cụ và cùng phạm vi đo.

## 7. Ví dụ: một dòng được chạy nhưng nhánh vẫn thiếu

Xét hàm:

```java
boolean canAccess(boolean authenticated, boolean owner, boolean admin) {
    if (authenticated && (owner || admin)) {
        return true;
    }
    return false;
}
```

Giả sử chỉ có một test:

```java
assertTrue(canAccess(true, true, false));
```

Test đi qua dòng `if`, dòng `return true` và xác minh một trường hợp được phép truy cập. Dòng `return false` chưa chạy. Line coverage có thể cho thấy phần lớn các dòng trong hàm đã được thực thi, nhưng chưa thể kết luận logic phân quyền đã được kiểm tra đầy đủ.

Những trường hợp cần cân nhắc thêm:

| Trường hợp | authenticated | owner | admin | Kết quả mong đợi |
|---|---:|---:|---:|---|
| Người sở hữu đã đăng nhập | true | true | false | Cho phép |
| Quản trị viên đã đăng nhập | true | false | true | Cho phép |
| Chưa đăng nhập | false | true | true | Từ chối |
| Đã đăng nhập nhưng không có vai trò | true | false | false | Từ chối |

Các test này kiểm tra các kết quả điều khiển và quy tắc nghiệp vụ quan trọng. Tuy vậy, chỉ branch coverage chưa chắc đã chứng minh mọi điều kiện con có tác động độc lập đã được kiểm tra. Nhóm có thể cần condition coverage hoặc Modified Condition/Decision Coverage (MC/DC) trong những hệ thống có yêu cầu an toàn hoặc độ tin cậy cao.

## 8. Branch coverage không phải condition coverage hay path coverage

Các metric này thường bị nhầm lẫn:

| Metric | Điều kiện đạt | Ví dụ câu hỏi |
|---|---|---|
| **Line coverage** | Mỗi dòng có thể thực thi đã chạy ít nhất một lần. | Dòng điều kiện đã được chạy chưa? |
| **Branch coverage** | Mỗi kết quả nhánh được công cụ nhận diện đã chạy. | Cả nhánh true và false đã được đi qua chưa? |
| **Condition coverage** | Mỗi điều kiện con có cả kết quả true và false theo định nghĩa công cụ. | `owner` từng true và false chưa? |
| **Path coverage** | Các đường đi qua chương trình được kiểm tra theo phạm vi định nghĩa. | Những tổ hợp đường đi qua nhiều nhánh đã được thực thi chưa? |
| **MC/DC** | Mỗi điều kiện con được chứng minh có thể độc lập làm thay đổi kết quả quyết định, theo tiêu chí MC/DC. | Thay đổi riêng `owner` có làm thay đổi kết quả khi các điều kiện khác được giữ phù hợp không? |

Path coverage toàn diện thường không khả thi với chương trình có vòng lặp hoặc nhiều nhánh vì số đường đi có thể rất lớn hoặc vô hạn. MC/DC thường được dùng trong một số lĩnh vực có yêu cầu an toàn nghiêm ngặt; không nên đồng nhất nó với branch coverage thông thường.

## 9. Chọn loại coverage theo mục tiêu kiểm thử

| Mục tiêu | Metric hữu ích | Lý do |
|---|---|---|
| Tìm vùng mã chưa từng chạy | Line coverage | Dễ nhìn ra file và dòng thiếu test. |
| Kiểm tra điều kiện và luồng quyết định | Branch coverage | Cho biết nhánh điều khiển nào chưa được thực thi. |
| Phân tích chi tiết lệnh ở mức bytecode/runtime | Instruction coverage | Phát hiện lệnh chưa chạy ngay cả khi dòng nguồn đã được đánh dấu covered. |
| Kiểm tra logic nhiều điều kiện độc lập | Condition coverage hoặc MC/DC nếu phù hợp | Giúp kiểm tra tác động của từng điều kiện con. |
| Kiểm tra luồng nghiệp vụ quan trọng | Kết hợp coverage với test theo kịch bản | Coverage đơn thuần không thể xác minh quy tắc nghiệp vụ. |

Với ứng dụng thông thường, line coverage và branch coverage thường là hai chỉ số dễ hành động. Instruction coverage có ích khi analyzer hỗ trợ và nhóm cần điều tra chi tiết hơn. Với hệ thống có yêu cầu an toàn cao, cần áp dụng tiêu chuẩn và phương pháp kiểm thử phù hợp với lĩnh vực thay vì dựa vào một metric chung.

## 10. Những yếu tố ảnh hưởng đến kết quả coverage

Coverage không chỉ phụ thuộc vào test. Cấu hình build và phạm vi đo cũng quyết định kết quả.

### Source và test scope

Xác định rõ mã sản phẩm nào được tính vào mẫu số. Thông thường, test code không nên được tính như production code khi báo cáo coverage của mã sản phẩm. Mã sinh tự động, mã vendor, file cấu hình và thư viện bên thứ ba cần chính sách riêng. Loại trừ quá rộng có thể làm coverage trông cao hơn thực tế.

### Build và instrumentation

Tool cần instrument đúng artifact hoặc thu thập đúng dữ liệu runtime. Nếu test chạy trên một build nhưng report phân tích class file của build khác, coverage có thể thiếu hoặc không khớp source. Với instruction coverage dựa trên bytecode, phiên bản compiler và tối ưu hóa có thể ảnh hưởng số lượng lệnh.

### Source mapping và debug information

Line coverage cần liên hệ lệnh thực thi với dòng nguồn. Thiếu debug information, source map hoặc class file tương ứng có thể làm report không hiển thị chính xác vị trí. Cần kiểm tra cấu hình build và artifact dùng để tạo báo cáo.

### Test suite được chạy

Report chỉ phản ánh những test thực sự chạy trong phiên đo. Nếu CI chỉ chạy unit test mà không chạy integration test, những nhánh chỉ được thực thi qua tích hợp có thể chưa được tính. Khi gộp nhiều report, cần bảo đảm chúng thuộc cùng commit và không bị thiếu hoặc ghi đè.

### Mã không thể thực thi và ngoại lệ

Compiler có thể tạo mã không thể thực thi trong thực tế hoặc công cụ có thể loại một số cấu trúc khỏi mẫu số. Hãy hiểu cách công cụ xử lý generated code, defensive code, exception handler và code unreachable. Mọi exclusion cần có lý do và phạm vi hẹp.

## 11. Đọc một báo cáo coverage

Khi xem report, không chỉ nhìn phần trăm tổng thể. Hãy đọc theo thứ tự:

1. **Xác nhận commit và build.** Report có thuộc đúng commit đang review không? Artifact có khớp build đã chạy test không?
2. **Xác nhận loại metric.** Đây là line, branch hay instruction coverage? Công cụ định nghĩa đơn vị thế nào?
3. **Xác nhận mẫu số.** Tổng số dòng, nhánh hoặc lệnh có thể thực thi là bao nhiêu? Có file nào bị loại trừ?
4. **Xem phạm vi.** Report tính toàn codebase, module, test suite hay mã mới?
5. **Tìm vùng chưa được cover.** Ưu tiên module quan trọng, nhánh lỗi, điều kiện phân quyền và xử lý dữ liệu.
6. **Mở test tương ứng.** Kiểm tra assertion và dữ liệu test có xác minh hành vi mong đợi không.
7. **Đối chiếu thay đổi.** Xem diff để biết phần thiếu coverage có do PR tạo ra hay đã tồn tại.

Ví dụ một báo cáo có thể hiển thị:

| File | Line coverage | Branch coverage | Nhận xét |
|---|---:|---:|---|
| `OrderPolicy.java` | 92% | 68% | Dòng mã hầu hết đã chạy nhưng một số kết quả điều kiện còn thiếu. |
| `PaymentAdapter.java` | 84% | 82% | Cần xem thêm lỗi timeout và phản hồi từ cổng thanh toán. |
| `LegacyFormatter.java` | 45% | 30% | Vùng mã cũ có coverage thấp; cần đánh giá rủi ro và lập kế hoạch. |

Các số trong bảng là ví dụ minh họa. Không nên suy ra chất lượng test chỉ từ thứ tự phần trăm; cần mở chi tiết và xác minh các trường hợp quan trọng.

## 12. Sử dụng coverage trong PR và quality gate

Coverage có thể hỗ trợ quality gate, nhưng nên đặt điều kiện trên phần mã mới để tránh buộc một PR nhỏ phải giải quyết toàn bộ nợ test cũ.

Một quy trình có thể gồm:

1. CI checkout đúng commit và xác định baseline.
2. Build production code với cấu hình đã thống nhất.
3. Chạy các nhóm test cần thiết và thu thập coverage report.
4. Hợp nhất report nếu có nhiều test task, bảo đảm chúng cùng commit và cùng định nghĩa metric.
5. Phân tích line/branch/instruction coverage theo phạm vi đã chọn.
6. Quality gate đánh giá metric mã mới cùng các điều kiện khác.
7. PR hiển thị giá trị hiện tại, ngưỡng, số đơn vị được cover và link đến dòng/nhánh còn thiếu.

### Đặt ngưỡng có ý nghĩa

Không có một ngưỡng coverage phù hợp cho mọi dự án. Ngưỡng 80% có thể là mục tiêu khởi đầu của một nhóm, nhưng cần xem:

- Loại ứng dụng và mức rủi ro của module.
- Line hay branch coverage đang được dùng.
- Chất lượng assertion và các trường hợp biên.
- Khả năng kiểm thử của code tích hợp, adapter hoặc generated code.
- Mẫu số và quy mô phần mã mới.
- Độ ổn định của report và cách xử lý dữ liệu thiếu.

Không nên để gate pass khi report không được tạo hoặc thuộc sai commit. Trạng thái “không có dữ liệu” cần được phân biệt với coverage bằng 0 hoặc coverage đạt 100%.

### Kết hợp line và branch coverage

Một gate có thể dùng line coverage làm chỉ số dễ đọc, đồng thời đặt branch coverage cho module có nhiều logic quyết định. Không nên cộng hai phần trăm thành một điểm duy nhất vì chúng có mẫu số và ý nghĩa khác nhau. Hãy hiển thị từng metric và giải thích điều kiện nào làm gate fail.

## 13. Coverage cao nhưng test vẫn yếu

Coverage chỉ chứng minh mã đã được thực thi, không chứng minh test có khả năng phát hiện lỗi. Một số dấu hiệu test yếu:

- Không có assertion hoặc assertion quá rộng.
- Test chỉ kiểm tra kết quả “không null” thay vì xác minh giá trị và trạng thái cụ thể.
- Không kiểm tra nhánh lỗi, timeout, dữ liệu không hợp lệ hoặc quyền truy cập bị từ chối.
- Mock quá nhiều khiến test không xác minh tích hợp quan trọng.
- Test phụ thuộc thứ tự hoặc dữ liệu môi trường, làm kết quả không ổn định.
- Thay đổi logic nhưng test vẫn pass vì không kiểm tra hành vi đã thay đổi.

Một kỹ thuật bổ sung là mutation testing: công cụ tạo các thay đổi nhỏ có chủ đích trong mã, sau đó xem test có thất bại khi hành vi bị thay đổi không. Nếu nhiều mutation sống sót, test có thể chưa kiểm tra đủ. Mutation testing tốn thời gian và cũng có giới hạn; nó bổ sung bằng chứng chứ không thay thế review và thiết kế test.

## 14. Ví dụ: bổ sung test cho nhánh tính phí

Một PR thêm quy tắc miễn phí vận chuyển cho thành viên có đơn hàng đạt ngưỡng. Test ban đầu chỉ kiểm tra trường hợp thành viên và subtotal lớn hơn ngưỡng.

Report cho thấy dòng điều kiện đã chạy và nhánh miễn phí được thực thi. Tuy nhiên, nhánh tính phí mặc định chưa được kiểm tra. Reviewer yêu cầu bổ sung các trường hợp:

- Người dùng không phải thành viên nhưng subtotal cao.
- Thành viên có subtotal dưới ngưỡng.
- Thành viên có subtotal đúng bằng ngưỡng.
- Subtotal bằng 0 hoặc giá trị không hợp lệ theo quy tắc đầu vào.

Sau khi thêm test, line coverage có thể đạt 100% cho hàm và branch coverage tăng vì cả hai kết quả của điều kiện tổng thể đã được thực thi. Nếu điều kiện dùng toán tử ngắn mạch, nhóm còn kiểm tra các trường hợp để xác nhận từng phần của biểu thức được đánh giá đúng như mong đợi. Test phải assertion chính xác mức phí, không chỉ xác nhận hàm chạy mà không ném exception.

Ví dụ này cho thấy branch coverage giúp tìm khoảng trống trong luồng điều khiển, còn assertion xác nhận hành vi nghiệp vụ.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Xem line coverage là bằng chứng mọi nhánh đã được test. | Nhánh false, lỗi hoặc điều kiện con có thể chưa chạy. | Xem thêm branch coverage và test trường hợp biên. |
| Đồng nhất branch coverage với condition coverage. | Một số điều kiện con có thể chưa có cả hai kết quả. | Đọc định nghĩa metric; dùng condition coverage hoặc MC/DC khi cần. |
| Nghĩ instruction coverage giống số dòng đã chạy. | Bỏ qua các lệnh trong cùng dòng hoặc khác biệt bytecode. | Xem cách công cụ định nghĩa instruction và đối chiếu source. |
| So sánh tỷ lệ từ hai công cụ khác nhau. | Mẫu số và cách đếm có thể khác nhau. | So sánh cùng tool, version, cấu hình và loại coverage. |
| Tính test code vào coverage production. | Tỷ lệ không phản ánh phạm vi mã sản phẩm cần kiểm thử. | Tách source/test scope và công bố exclusion. |
| Loại trừ file để tăng coverage. | Mẫu số giảm giả tạo và vùng rủi ro biến mất khỏi report. | Chỉ loại trừ có lý do, phạm vi hẹp và được review. |
| Đặt gate chỉ dựa trên coverage tổng thể. | Nợ cũ làm PR mới bị chặn hoặc mã mới yếu bị che bởi mã cũ đã cover. | Theo dõi coverage mã mới và full-code coverage riêng. |
| Chạy test nhưng không kiểm tra report thuộc đúng commit. | Gate có thể đánh giá dữ liệu cũ hoặc sai build. | Gắn report với commit SHA và artifact tương ứng. |

## 16. Checklist đọc và sử dụng coverage

### Hiểu metric

- [ ] Biết công cụ đang đo line, branch hay instruction coverage.
- [ ] Hiểu đơn vị đếm và cách xử lý code không thể thực thi.
- [ ] Không nhầm branch coverage với condition coverage hoặc path coverage.
- [ ] Biết giới hạn của metric và không diễn giải coverage như bằng chứng test đúng.

### Xác minh report

- [ ] Report thuộc đúng commit và build.
- [ ] Test suite cần thiết đã chạy và report được hợp nhất đúng cách.
- [ ] Source, test, generated code và file loại trừ được cấu hình rõ.
- [ ] Mẫu số và phạm vi đo được hiển thị.
- [ ] Các nhánh quan trọng, đường lỗi và trường hợp biên đã được xem xét.

### Áp dụng trong CI

- [ ] Baseline và phạm vi mã mới chính xác.
- [ ] Line và branch coverage được hiển thị riêng nếu cùng sử dụng.
- [ ] Ngưỡng gate phù hợp với rủi ro và loại metric.
- [ ] Report thiếu hoặc lỗi không bị xem như pass.
- [ ] PR có liên kết đến dòng/nhánh chưa được cover và test liên quan.

Line coverage cho biết dòng mã nào đã chạy; branch coverage cho biết các kết quả rẽ nhánh nào đã được thực thi; instruction coverage cho biết những lệnh ở mức thực thi nào đã chạy theo định nghĩa của công cụ. Khi đọc đúng đơn vị đo, xác minh phạm vi và kết hợp với assertion cùng bối cảnh nghiệp vụ, nhóm có thể dùng coverage để tìm khoảng trống kiểm thử và cải thiện chất lượng mã qua từng commit và PR.
