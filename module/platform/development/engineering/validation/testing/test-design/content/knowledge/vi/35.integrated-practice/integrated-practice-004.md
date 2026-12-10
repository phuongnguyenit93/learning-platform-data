# Tạo tập test cấu hình bằng pairwise có ràng buộc

Một sản phẩm thường có nhiều yếu tố cấu hình cùng ảnh hưởng đến hành vi: hệ điều hành, trình duyệt, loại tài khoản, phương thức xác thực, thiết bị, ngôn ngữ, mạng hoặc feature flag. Nếu kiểm thử mọi tổ hợp, số lượng test có thể tăng rất nhanh. Pairwise testing giảm số cấu hình cần chạy bằng cách bảo đảm mọi cặp giá trị khả thi giữa hai yếu tố đều xuất hiện ít nhất một lần.

Tuy nhiên, cấu hình thực tế thường có ràng buộc. Một số tổ hợp không hợp lệ hoặc không được sản phẩm hỗ trợ. Ví dụ tài khoản quản trị bắt buộc bật MFA; một trình duyệt chỉ được hỗ trợ trên một hệ điều hành; hoặc một phương thức thanh toán chỉ khả dụng ở một quốc gia. Nếu tạo pairwise như thể mọi tổ hợp đều hợp lệ rồi loại các dòng sai sau cùng, tập test có thể mất các cặp cần bao phủ mà không ai nhận ra.

Pairwise có ràng buộc (constrained pairwise testing) kết hợp mô hình yếu tố/giá trị với các quy tắc hợp lệ để tạo một tập cấu hình nhỏ hơn nhưng vẫn bao phủ mọi cặp giá trị có thể xuất hiện trong một cấu hình hợp lệ. Bài học này đi qua toàn bộ quy trình: xác định yếu tố, mô tả constraint, xác định cặp khả thi, tạo covering set, kiểm tra coverage và chuyển từng cấu hình thành test case có thể thực thi.

Sau bài học, người học có thể:

- Xác định factor và level từ yêu cầu cấu hình.
- Phân biệt full combinatorial testing, pairwise và kiểm thử theo rủi ro.
- Biểu diễn constraint dạng cấm, bắt buộc, điều kiện và phụ thuộc.
- Xác định các cặp giá trị khả thi dựa trên tập cấu hình hợp lệ.
- Tạo covering set nhỏ và kiểm tra pairwise coverage độc lập.
- Phát hiện lỗi khi lọc cấu hình không hợp lệ sau khi sinh test.
- Bổ sung test cho tương tác bậc cao hoặc rủi ro đặc biệt.
- Chuyển từng hàng cấu hình thành test case có dữ liệu, expected result và traceability.
- Báo cáo rõ phạm vi, constraint, coverage và giới hạn của tập test.

## 1. Bài toán tổ hợp cấu hình

Giả sử một ứng dụng web chạy trên nhiều hệ điều hành, trình duyệt, loại tài khoản, cấu hình bảo mật và điều kiện mạng. Mỗi yếu tố có nhiều giá trị. Nếu kiểm thử toàn bộ tổ hợp, số test bằng tích số level của từng factor.

Ví dụ có 5 factor:

- Operating system: Windows, macOS, Linux.
- Browser: Chrome, Firefox, Safari.
- Account role: Viewer, Editor, Admin.
- MFA: Disabled, TOTP, Security key.
- Network: Stable, Intermittent.

Số cấu hình trước khi xét constraint:

\[
3 \times 3 \times 3 \times 3 \times 2 = 162
\]

Nếu thêm ngôn ngữ, phiên bản ứng dụng hoặc loại tenant, số tổ hợp tăng nhanh. Full combinatorial testing có thể quá tốn thời gian cho mỗi lần regression.

### 1.1. Vì sao pairwise thường hữu ích?

Nhiều defect cấu hình xuất hiện do tương tác giữa hai yếu tố, ví dụ:

- Browser và operating system.
- Role và permission.
- MFA và authentication method.
- Network và retry policy.
- Locale và format dữ liệu.

Pairwise đặt mục tiêu bảo đảm mọi cặp level giữa mọi cặp factor đều được xuất hiện trong ít nhất một test. Nó giảm số hàng cần chạy so với toàn bộ tổ hợp, nhưng vẫn có hệ thống bao phủ rõ ràng.

### 1.2. Pairwise không chứng minh mọi tổ hợp đều đúng

Pairwise không bảo đảm phát hiện mọi lỗi tương tác ba, bốn hoặc nhiều yếu tố. Nếu defect chỉ xuất hiện khi Admin + Security Key + Safari + Intermittent Network cùng xảy ra, pairwise có thể bỏ sót vì không kiểm tra tổ hợp bốn chiều đó.

Do đó, pairwise là kỹ thuật chọn test theo tương tác bậc hai. Cần bổ sung test theo risk, lịch sử defect, kiến trúc và yêu cầu cụ thể.

## 2. Factor, level và test configuration

Một mô hình cấu hình gồm các factor và level:

- **Factor:** yếu tố có thể thay đổi trong cấu hình.
- **Level:** giá trị được chọn cho một factor.
- **Configuration/test row:** một tổ hợp chọn đúng một level cho mỗi factor.
- **Constraint:** quy tắc xác định tổ hợp nào hợp lệ hoặc không hợp lệ.
- **Covering set:** tập configuration được chọn để đáp ứng mục tiêu coverage.

Ví dụ:

| Factor | Level |
|---|---|
| Account type | Standard, Privileged |
| Browser | Chromium, Firefox |
| MFA | Off, On |
| Network | Stable, Intermittent |

Một configuration có thể là:

| Account type | Browser | MFA | Network |
|---|---|---|---|
| Privileged | Chromium | On | Stable |

Mỗi hàng phải có đúng một giá trị cho mỗi factor. Không để trống level trừ khi “Not configured” là một trạng thái hợp lệ và được mô hình hóa như một level riêng.

### 2.1. Chọn factor từ requirement

Factor nên được lấy từ các biến thể có thể làm thay đổi hành vi hoặc rủi ro, ví dụ:

- Nền tảng và phiên bản được hỗ trợ.
- Vai trò hoặc loại tài khoản.
- Phương thức xác thực.
- Cấu hình bảo mật.
- Trạng thái mạng.
- Ngôn ngữ/locale.
- Loại dữ liệu hoặc định dạng.
- Feature flag hoặc cấu hình triển khai.

Không đưa mọi thuộc tính dữ liệu vào mô hình chỉ vì chúng có thể thay đổi. Ưu tiên yếu tố có ảnh hưởng tới rule, path, compatibility hoặc failure mode.

### 2.2. Level cần rõ và loại trừ lẫn nhau

Level phải có định nghĩa để người khác hiểu và tái tạo. Ví dụ “Mạng chậm” cần được chuyển thành profile đo được, chẳng hạn độ trễ, băng thông và tỷ lệ mất gói đã thống nhất. Nếu level mơ hồ, test configuration không tái lập được.

### 2.3. Không trộn factor với expected result

“Đăng nhập thành công” thường là expected result, không phải factor. “MFA On/Off” là factor vì nó là cấu hình đầu vào. Nếu kết quả được dùng như factor, mô hình có thể trộn lẫn điều kiện với outcome.

## 3. Các mức độ bao phủ tổ hợp

### 3.1. Full combinatorial coverage

Full combinatorial testing chạy tất cả tổ hợp hợp lệ. Nó cung cấp coverage đầy đủ trong mô hình factor/level đã định nghĩa, nhưng số test có thể rất lớn.

### 3.2. Pairwise coverage

Pairwise yêu cầu mọi cặp level khả thi giữa mỗi cặp factor xuất hiện ít nhất một lần trong tập test.

Nếu factor A có level A1/A2 và factor B có level B1/B2, các cặp cần phủ là:

- A1-B1.
- A1-B2.
- A2-B1.
- A2-B2.

Khi có constraint, chỉ những cặp có thể xuất hiện trong ít nhất một configuration hợp lệ mới thuộc tập cặp cần phủ.

### 3.3. Higher-order coverage

- 2-way: mọi cặp level.
- 3-way: mọi bộ ba level khả thi.
- 4-way: mọi bộ bốn level khả thi.

Tăng strength thường làm số hàng tăng. Chọn strength theo mức rủi ro và bằng chứng về tương tác, không mặc định higher-order luôn tốt hơn.

### 3.4. Pairwise không phải kiểm thử ngẫu nhiên

Một tập test có ít hàng chưa chắc là pairwise. Pairwise cần một tiêu chí coverage có thể kiểm tra: mọi cặp khả thi giữa mọi cặp factor phải xuất hiện. Không thể đánh giá chỉ bằng cảm giác rằng các giá trị đã được “trộn đều”.

## 4. Constraint là gì?

Constraint là quy tắc giới hạn tổ hợp factor/level. Nó có thể xuất phát từ yêu cầu sản phẩm, ma trận hỗ trợ, kiến trúc hoặc giới hạn môi trường.

### 4.1. Constraint cấm

Một cặp hoặc tổ hợp không được phép.

Ví dụ:

- Browser = Safari chỉ hợp lệ khi OS = macOS.
- Account type = Privileged không được đi cùng MFA = Off.

### 4.2. Constraint bắt buộc

Một điều kiện buộc factor khác phải có giá trị nhất định.

Ví dụ:

- Nếu Role = Admin thì MFA = On.
- Nếu Payment = BankTransfer thì Country phải thuộc nhóm hỗ trợ chuyển khoản.

### 4.3. Constraint phụ thuộc

Level của factor này quyết định level nào được phép ở factor khác.

Ví dụ:

- Nếu Authentication = SSO thì Identity Provider phải là Corporate.
- Nếu Deployment = OnPremise thì CloudRegion không áp dụng.

### 4.4. Constraint loại trừ theo điều kiện

Ví dụ:

- Nếu Browser = LegacyBrowser thì FeatureX phải Off.
- Nếu Network = Offline thì Operation = ReadOnly.

### 4.5. Phân biệt constraint và expected failure

Nếu một tổ hợp bị sản phẩm từ chối theo thiết kế, cần xác định mục tiêu test:

- Không đưa tổ hợp đó vào valid configuration covering set nếu nó không thể tồn tại trong cấu hình hợp lệ.
- Có thể tạo negative test riêng để xác minh hệ thống từ chối cấu hình sai nếu yêu cầu có quy định.

Không được bỏ qua kiểm tra validation constraint chỉ vì tổ hợp không xuất hiện trong pairwise set.

## 5. Mô hình hóa constraint chính xác

Một constraint cần mô tả điều kiện, phạm vi và căn cứ. Không nên chỉ ghi chú bằng văn bản rồi để người tạo test tự suy diễn.

Ví dụ:

~~~text
IF AccountType = Privileged
THEN MFA = On

IF Browser = Safari
THEN OS = macOS
~~~

Có thể viết dưới dạng biểu thức:

\[
(AccountType = Privileged) \Rightarrow (MFA = On)
\]

\[
(Browser = Safari) \Rightarrow (OS = macOS)
\]

### 5.1. Constraint phải xuất phát từ rule đã xác nhận

Không tự tạo constraint chỉ để giảm số hàng. Nếu sản phẩm thực sự hỗ trợ một tổ hợp, loại bỏ nó khỏi mô hình sẽ làm mất coverage. Mỗi constraint nên truy vết tới requirement, compatibility matrix hoặc quyết định kỹ thuật có owner.

### 5.2. Kiểm tra constraint có mâu thuẫn không

Ví dụ:

- Admin bắt buộc MFA On.
- Admin bắt buộc MFA Off.

Hai rule này làm mọi cấu hình Admin không hợp lệ. Trước khi sinh test, cần phát hiện mâu thuẫn và yêu cầu làm rõ. Không âm thầm bỏ một rule.

### 5.3. Phân biệt không áp dụng và không hợp lệ

Một factor có thể không áp dụng trong một nhánh. Ví dụ khi Auth = Password, IdentityProvider không được sử dụng. Có thể mô hình hóa bằng level N/A có điều kiện hoặc bằng biến phụ thuộc. Phải phân biệt N/A với một giá trị thực có thể được chọn.

### 5.4. Constraint không nên quá rộng

Một rule như “Browser Safari không được dùng” sẽ loại mọi Safari configuration, trong khi yêu cầu có thể chỉ cấm Safari trên Windows/Linux. Hãy mô tả điều kiện hẹp và chính xác.

## 6. Xác định các cặp khả thi

Pairwise có ràng buộc không yêu cầu phủ các cặp không thể xuất hiện trong bất kỳ cấu hình hợp lệ nào. Trước khi tạo covering set, cần xác định tập configuration hợp lệ hoặc suy ra tập feasible pairs từ constraint.

Quy trình:

1. Liệt kê mọi factor và level.
2. Viết các constraint có nguồn truy vết.
3. Xác định cấu hình nào hợp lệ.
4. Với từng cặp factor, liệt kê các cặp level xuất hiện trong ít nhất một cấu hình hợp lệ.
5. Đưa các feasible pairs vào coverage checklist.
6. Không tính cặp bị constraint cấm là một coverage gap.

### 6.1. Ví dụ constraint

Với AccountType và MFA:

- Standard + Off: hợp lệ.
- Standard + On: hợp lệ.
- Privileged + On: hợp lệ.
- Privileged + Off: không hợp lệ vì Admin bắt buộc MFA.

Do đó, cặp Privileged + Off không phải feasible pair cần phủ trong valid pairwise set. Tuy nhiên, nếu cần test cấu hình sai bị từ chối, hãy tạo negative validation test riêng.

### 6.2. Đừng lọc sau khi đã tạo pairwise mà không kiểm tra lại

Một cách làm sai thường gặp:

1. Sinh pairwise không constraint.
2. Xóa các hàng không hợp lệ.
3. Gọi phần còn lại là pairwise.

Khi xóa hàng, một số cặp khả thi có thể biến mất. Kết quả không còn bảo đảm pairwise coverage. Phải tạo covering set có xét constraint hoặc chạy coverage checker sau khi lọc và bổ sung hàng còn thiếu.

## 7. Bài thực hành: cấu hình truy cập ứng dụng web

Ta sẽ tạo một tập test cấu hình cho luồng truy cập workspace. Mục tiêu là kiểm tra tương tác giữa loại tài khoản, trình duyệt, MFA và điều kiện mạng.

### 7.1. Xác định factor và level

| Mã | Factor | Level 0 | Level 1 |
|---|---|---|---|
| F1 | Account type | Standard | Privileged |
| F2 | Browser | Chromium | Firefox |
| F3 | MFA | Off | On |
| F4 | Network | Stable | Intermittent |

### 7.2. Requirement và constraint

- Standard account có thể dùng MFA Off hoặc On.
- Privileged account bắt buộc MFA On.
- Cả Chromium và Firefox đều nằm trong browser support scope của bài thực hành.
- Stable và Intermittent là hai profile mạng đã được định nghĩa trong test lab.
- Mọi tổ hợp khác đều hợp lệ trong ví dụ này.

Constraint duy nhất:

\[
F1 = Privileged \Rightarrow F3 = On
\]

Tổng số tổ hợp không xét constraint là:

\[
2 \times 2 \times 2 \times 2 = 16
\]

Có 4 tổ hợp bị loại vì Privileged + MFA Off, tương ứng với hai browser và hai network profile. Do đó còn 12 cấu hình hợp lệ.

### 7.3. Liệt kê feasible pairs

| Cặp factor | Các cặp level khả thi |
|---|---|
| Account type × Browser | Standard-Chromium, Standard-Firefox, Privileged-Chromium, Privileged-Firefox |
| Account type × MFA | Standard-Off, Standard-On, Privileged-On |
| Account type × Network | Standard-Stable, Standard-Intermittent, Privileged-Stable, Privileged-Intermittent |
| Browser × MFA | Chromium-Off, Chromium-On, Firefox-Off, Firefox-On |
| Browser × Network | Chromium-Stable, Chromium-Intermittent, Firefox-Stable, Firefox-Intermittent |
| MFA × Network | Off-Stable, Off-Intermittent, On-Stable, On-Intermittent |

Tổng cộng có 23 feasible pairs cần bao phủ. Cặp Privileged-Off không nằm trong danh sách vì constraint cấm.

## 8. Tạo covering set pairwise

Một covering set là tập các hàng cấu hình hợp lệ sao cho mọi feasible pair đều xuất hiện ít nhất một lần.

Với bài thực hành này, một tập 5 hàng đáp ứng pairwise coverage:

| Test ID | Account type | Browser | MFA | Network |
|---|---|---|---|---|
| PW-01 | Privileged | Chromium | On | Stable |
| PW-02 | Privileged | Firefox | On | Intermittent |
| PW-03 | Standard | Firefox | Off | Stable |
| PW-04 | Standard | Chromium | On | Intermittent |
| PW-05 | Standard | Chromium | Off | Intermittent |

Mỗi hàng thỏa constraint. Không có hàng nào có Privileged + MFA Off.

### 8.1. Kiểm tra các cặp Account type × Browser

- Privileged-Chromium: PW-01.
- Privileged-Firefox: PW-02.
- Standard-Firefox: PW-03.
- Standard-Chromium: PW-04 hoặc PW-05.

Cả 4 feasible pairs đều có mặt.

### 8.2. Kiểm tra Account type × MFA

- Privileged-On: PW-01 và PW-02.
- Standard-On: PW-04.
- Standard-Off: PW-03 và PW-05.

Cả 3 feasible pairs đều có mặt.

### 8.3. Kiểm tra Account type × Network

- Privileged-Stable: PW-01.
- Privileged-Intermittent: PW-02.
- Standard-Stable: PW-03.
- Standard-Intermittent: PW-04 hoặc PW-05.

Cả 4 feasible pairs đều có mặt.

### 8.4. Kiểm tra Browser × MFA

- Chromium-On: PW-01 và PW-04.
- Chromium-Off: PW-05.
- Firefox-On: PW-02.
- Firefox-Off: PW-03.

Cả 4 feasible pairs đều có mặt.

### 8.5. Kiểm tra Browser × Network

- Chromium-Stable: PW-01.
- Chromium-Intermittent: PW-04 và PW-05.
- Firefox-Stable: PW-03.
- Firefox-Intermittent: PW-02.

Cả 4 feasible pairs đều có mặt.

### 8.6. Kiểm tra MFA × Network

- On-Stable: PW-01.
- On-Intermittent: PW-02 và PW-04.
- Off-Stable: PW-03.
- Off-Intermittent: PW-05.

Cả 4 feasible pairs đều có mặt.

### 8.7. Kết quả coverage

| Cặp factor | Feasible pairs | Đã phủ | Kết quả |
|---|---:|---:|---|
| F1 × F2 | 4 | 4 | PASS |
| F1 × F3 | 3 | 3 | PASS |
| F1 × F4 | 4 | 4 | PASS |
| F2 × F3 | 4 | 4 | PASS |
| F2 × F4 | 4 | 4 | PASS |
| F3 × F4 | 4 | 4 | PASS |
| **Tổng** | **23** | **23** | **PASS** |

Tập 5 hàng này đạt 100% feasible pair coverage theo mô hình và constraint đã nêu. Điều đó không có nghĩa là mọi tổ hợp 4 yếu tố đã được chạy hoặc mọi lỗi cấu hình đều được phát hiện.

## 9. Vì sao không thể chỉ dùng 4 hàng trong ví dụ?

Một tập pairwise cần bao phủ đồng thời các cặp của tất cả factor. Constraint làm giảm tập hợp hợp lệ, nhưng không có nghĩa số hàng tối thiểu luôn giảm theo cùng tỷ lệ.

Trong ví dụ, các hàng Privileged đều bắt buộc MFA On. Để bao phủ AccountType × Browser và AccountType × Network, các hàng Privileged phải có cả hai browser và cả hai network profile. Các hàng Standard phải bổ sung những cặp MFA × Browser và MFA × Network còn thiếu. Tập 5 hàng đáp ứng các yêu cầu này.

Khi đánh giá một tập nhỏ hơn, hãy kiểm tra từng feasible pair thay vì dựa trên số hàng. Nếu còn một cặp chưa xuất hiện, tập đó chưa đạt pairwise.

## 10. Tạo test case thực thi từ mỗi configuration

Configuration chỉ mô tả điều kiện đầu vào. Để trở thành test case, mỗi hàng cần có precondition, hành động, expected result, dữ liệu và bằng chứng.

### 10.1. Test PW-01

- Account type: Privileged.
- Browser: Chromium.
- MFA: On.
- Network: Stable.

**Precondition:**

- Tài khoản privileged đang hoạt động.
- MFA đã được đăng ký.
- Workspace cho phép đăng nhập.
- Browser và profile mạng được cố định.

**Steps:**

1. Mở workspace bằng Chromium.
2. Nhập credential hợp lệ.
3. Hoàn tất MFA.
4. Chờ trang workspace tải xong.
5. Mở trang quản trị chỉ dành cho privileged account.

**Expected result:**

- Đăng nhập thành công sau MFA.
- Session được tạo với role privileged.
- Trang quản trị truy cập được.
- Audit event ghi nhận đúng account và thời điểm.

### 10.2. Test PW-02

- Account type: Privileged.
- Browser: Firefox.
- MFA: On.
- Network: Intermittent.

**Mục tiêu bổ sung:**

- Kiểm tra luồng MFA trong browser khác.
- Kiểm tra retry hoặc thông báo khi mạng gián đoạn.
- Xác minh không tạo nhiều session hoặc request xác thực trùng.

### 10.3. Test PW-03

- Account type: Standard.
- Browser: Firefox.
- MFA: Off.
- Network: Stable.

**Expected result:**

- Đăng nhập thành công theo policy cho standard account.
- Không yêu cầu MFA nếu policy cho phép tắt.
- Không truy cập được trang quản trị.
- Session giữ role standard.

### 10.4. Test PW-04

- Account type: Standard.
- Browser: Chromium.
- MFA: On.
- Network: Intermittent.

**Expected result:**

- Luồng MFA hoạt động trên Chromium.
- Khi mạng gián đoạn, hệ thống hiển thị trạng thái có thể hiểu và cho phép thử lại an toàn.
- Không tạo session xác thực trùng.

### 10.5. Test PW-05

- Account type: Standard.
- Browser: Chromium.
- MFA: Off.
- Network: Intermittent.

**Expected result:**

- Đăng nhập thành công theo policy.
- Hệ thống xử lý mạng gián đoạn mà không báo thành công giả.
- Role standard được giữ đúng.
- Không có yêu cầu MFA ngoài policy.

### 10.6. Không dùng một expected result chung cho mọi hàng

Pairwise bảo đảm coverage của cặp cấu hình, không thay thế việc xác định expected result. Mỗi hàng có thể kích hoạt rule hoặc side effect khác nhau. Nếu tất cả test chỉ assert HTTP 200, test có thể bỏ sót role sai, MFA bị bỏ qua hoặc session trùng.

## 11. Negative test cho constraint

Valid pairwise set chỉ chứa cấu hình hợp lệ. Các constraint quan trọng cũng cần được kiểm tra bằng negative test riêng nếu sản phẩm có chức năng nhận hoặc lưu cấu hình.

Ví dụ:

| Test ID | Cấu hình sai | Expected result |
|---|---|---|
| CN-01 | Privileged + MFA Off | Bị từ chối với lỗi policy rõ ràng |
| CN-02 | Browser không được hỗ trợ trên OS đã chọn | Bị từ chối khi lưu cấu hình |
| CN-03 | SSO nhưng thiếu Identity Provider bắt buộc | Không cho kích hoạt cấu hình |
| CN-04 | Network Offline nhưng operation yêu cầu kết nối | Hiển thị trạng thái không khả dụng, không báo thành công |

Không đưa các hàng negative này vào valid pairwise coverage như thể chúng là cấu hình hợp lệ. Theo dõi riêng validation coverage và valid configuration coverage.

## 12. Thuật toán tạo constrained pairwise

Khi số factor/level lớn, tạo covering set thủ công sẽ khó. Có thể dùng công cụ pairwise/covering-array hỗ trợ constraint.

Một quy trình khái quát:

1. Nhập factor và level.
2. Nhập constraint dưới dạng biểu thức hoặc rule được công cụ hỗ trợ.
3. Công cụ xác định các cấu hình hợp lệ.
4. Xác định feasible pairs giữa từng cặp factor.
5. Tạo tập hàng phủ các feasible pairs.
6. Xuất test configuration.
7. Chạy coverage checker độc lập.
8. Bổ sung test theo risk hoặc higher-order interaction.

### 12.1. Greedy set cover

Một heuristic đơn giản:

- Khởi tạo tập feasible pairs chưa được phủ.
- Liệt kê các configuration hợp lệ.
- Chọn configuration phủ được nhiều cặp chưa phủ nhất.
- Đánh dấu các cặp đó đã được phủ.
- Lặp lại đến khi không còn cặp chưa phủ.
- Tối ưu lại số hàng nếu cần.

Greedy là heuristic; nó không bảo đảm tìm được tập nhỏ nhất toàn cục. Với mô hình lớn, công cụ có thể dùng thuật toán covering array chuyên dụng như IPOG hoặc kỹ thuật tìm kiếm khác.

### 12.2. Pseudocode kiểm tra coverage

~~~text
validConfigurations = allConfigurations filtered by constraints

feasiblePairs = empty set
for each pair of factors (Fi, Fj):
    for each valid configuration:
        add (Fi, value_i, Fj, value_j) to feasiblePairs

coveredPairs = empty set
for each selected test row:
    for each pair of factors (Fi, Fj):
        add (Fi, value_i, Fj, value_j) to coveredPairs

missingPairs = feasiblePairs minus coveredPairs

PASS if missingPairs is empty
FAIL otherwise
~~~

Coverage checker nên độc lập với logic tạo test. Nếu generator và checker dùng cùng một lỗi trong cách hiểu constraint, cả hai có thể cùng báo PASS sai.

### 12.3. Kiểm tra constraint riêng

Ngoài pairwise coverage, xác minh mọi hàng được chọn thỏa tất cả constraint. Hai assertion cần có:

- Không có configuration vi phạm constraint.
- Không có feasible pair nào bị thiếu.

Đạt một điều kiện không tự động chứng minh điều kiện còn lại.

## 13. Các loại constraint nâng cao

### 13.1. Constraint dạng implication

Nếu A = a1 thì B phải bằng b2.

Ví dụ:

~~~text
IF PaymentMethod = BankTransfer
THEN Country = VN
~~~

### 13.2. Constraint dạng exclusion

Hai level không được xuất hiện cùng nhau.

~~~text
NOT (Browser = Legacy AND FeatureFlag = NewRenderer)
~~~

### 13.3. Constraint nhiều điều kiện

~~~text
IF Role = Admin AND Auth = SSO
THEN MFA = On
~~~

### 13.4. Constraint dạng cardinality

Một số cấu hình giới hạn số option được bật:

~~~text
At most 2 optional plugins may be enabled
At least 1 recovery method must be configured
~~~

Các constraint cardinality cần được biểu diễn chính xác trong công cụ hoặc bộ kiểm tra. Nếu công cụ không hỗ trợ, cần tiền xử lý có kiểm soát và xác minh coverage sau khi lọc.

### 13.5. Constraint phụ thuộc phiên bản

Một level chỉ được hỗ trợ từ phiên bản nhất định:

~~~text
IF AppVersion < 5.0
THEN FeatureX = Off
~~~

Ghi rõ version range và nguồn của compatibility rule. Khi version thay đổi, phải tạo lại tập feasible pairs và review coverage.

## 14. Khi nào pairwise chưa đủ?

Pairwise phù hợp với nhiều tương tác cấu hình nhưng không phải chiến lược duy nhất.

Cân nhắc 3-way hoặc test theo scenario khi:

- Defect lịch sử chỉ xuất hiện khi ba yếu tố cùng kết hợp.
- Một transaction đi qua nhiều feature flag và state.
- Có rủi ro bảo mật khi kết hợp role, tenant và authentication.
- Có tương tác phức tạp giữa browser, OS và hardware.
- Một số cấu hình hiếm nhưng tác động rất cao.
- Requirement chỉ được đáp ứng khi nhiều điều kiện cùng thỏa.

Ví dụ:

- Admin + SSO + MFA Off có thể là tổ hợp bị cấm cần negative test.
- Safari + macOS + WebAuthn có thể cần test 3-way nếu lịch sử defect cho thấy vấn đề riêng.
- Intermittent network + Retry enabled + Payment timeout có thể tạo rủi ro giao dịch trùng.

### 14.1. Risk-based augmentation

Sau pairwise, thêm các test bắt buộc theo risk:

- Test security boundary quan trọng.
- Test trạng thái đầu/cuối đặc biệt.
- Test recovery và idempotency.
- Test cấu hình được dùng nhiều nhất.
- Test cấu hình hiếm nhưng có tác động lớn.
- Test đã từng gây incident.

Ghi các test bổ sung riêng để biết phần nào thuộc pairwise set và phần nào được thêm theo risk.

## 15. Đánh giá độ bao phủ và chất lượng mô hình

Một tập pairwise tốt cần kiểm tra cả mô hình và test rows.

### 15.1. Coverage checklist

- Mỗi factor có mô tả và nguồn requirement.
- Mỗi level có định nghĩa rõ.
- Constraint có owner và căn cứ.
- Không có constraint mâu thuẫn.
- Mọi test row đều hợp lệ.
- Feasible pairs được xác định từ tập cấu hình hợp lệ.
- Mọi feasible pair được phủ ít nhất một lần.
- Các negative test cho constraint được quản lý riêng.
- Test bổ sung theo risk được ghi rõ.
- Test ID và traceability được duy trì.

### 15.2. Pair coverage không phải branch coverage

Một tập pairwise có thể bao phủ mọi cặp level nhưng không chạy mọi branch trong code. Ngược lại, branch coverage cao không chứng minh mọi cấu hình được kiểm tra. Báo cáo hai chỉ số theo mục tiêu riêng.

### 15.3. Coverage có thể thay đổi khi constraint thay đổi

Nếu thêm hoặc bỏ một constraint, tập feasible pairs có thể thay đổi. Cần sinh hoặc kiểm tra lại covering set. Không giữ nguyên tuyên bố 100% pairwise coverage sau khi mô hình factor/constraint đã thay đổi mà chưa xác minh.

## 16. Quản lý dữ liệu và môi trường cho từng hàng

Mỗi configuration cần dữ liệu và môi trường có thể tái lập.

Ghi lại:

- Test ID và configuration ID.
- Phiên bản ứng dụng.
- OS/browser/version.
- Account fixture và role.
- MFA enrollment state.
- Network profile.
- Feature flags.
- Seed hoặc dữ liệu phụ thuộc.
- Constraint set version.
- Expected result và evidence.

Không dùng chung tài khoản mutable cho nhiều hàng chạy song song nếu test có thể thay đổi MFA, session hoặc role. Tạo fixture riêng hoặc tuần tự hóa tài nguyên không thể nhân bản.

## 17. Mẫu test case cho constrained pairwise

~~~markdown
## Test ID: PW-01

- Requirement IDs:
- Factor model version:
- Constraint set version:
- Configuration row:
  - Account type:
  - Browser:
  - MFA:
  - Network:
- Pairwise pairs covered:
- Risk tags:

### Preconditions
- Account fixture:
- Account state:
- Browser and version:
- MFA enrollment:
- Network profile:
- Feature flags:

### Steps
1. Apply the configuration.
2. Start the user workflow.
3. Execute the defined action.
4. Observe the result and side effects.

### Expected result
- Business outcome:
- Authentication/session state:
- Authorization result:
- Error/retry behavior:
- Audit/telemetry evidence:

### Cleanup
- Revoke session:
- Reset MFA fixture:
- Restore network profile:
- Remove test data:

### Evidence
- Run ID:
- Environment:
- Logs/trace:
- Actual result:
- Pass/fail:
~~~

## 18. Ma trận quản lý factor và constraint

~~~markdown
## Model ID: CFG-WORKSPACE-01

### Factors
| ID | Factor | Levels | Requirement |
|---|---|---|---|
| F1 | Account type | Standard, Privileged | REQ-AUTH-01 |
| F2 | Browser | Chromium, Firefox | REQ-COMP-02 |
| F3 | MFA | Off, On | REQ-SEC-03 |
| F4 | Network | Stable, Intermittent | REQ-RES-04 |

### Constraints
| ID | Rule | Source | Owner |
|---|---|---|---|
| C-01 | Privileged implies MFA On | REQ-SEC-03 | Security owner |

### Coverage
- Strength: 2-way
- Feasible pair count: 23
- Covered pair count: 23
- Missing pairs: 0
- Invalid rows: 0
- Risk-based additions:
- Model version:
- Review date:
~~~

## 19. Những sai lầm thường gặp

**Sinh pairwise rồi xóa hàng vi phạm constraint mà không kiểm tra lại.** Việc xóa có thể làm mất feasible pair. Hãy chạy coverage checker sau mọi bước lọc.

**Coi mọi cặp giá trị là bắt buộc.** Pair bị constraint cấm không phải feasible pair. Phân biệt cặp không thể xảy ra với cặp chưa được test.

**Tự đặt constraint để giảm số test.** Constraint sai làm mất coverage. Mỗi rule phải có nguồn và owner.

**Coi N/A là một giá trị thông thường.** N/A có thể chỉ có nghĩa factor không áp dụng trong nhánh đó. Định nghĩa semantics rõ.

**Dùng pairwise để thay mọi test theo risk.** Pairwise không bảo đảm phát hiện lỗi 3-way hoặc rủi ro đặc biệt. Bổ sung test có chủ đích.

**Chỉ assert kết quả chung cho mọi configuration.** Các hàng có thể khác role, MFA hoặc retry behavior. Expected result phải phù hợp từng cấu hình.

**Không kiểm tra constraint bằng negative test.** Valid pairwise không chứng minh hệ thống từ chối cấu hình sai.

**Báo 100% coverage mà không nêu mô hình.** Phải ghi factor, level, constraint, strength và cách tính feasible pairs.

**Không version hóa mô hình.** Khi constraint thay đổi, coverage cũ có thể không còn đúng. Lưu model version và constraint set version.

**Chỉ dùng một công cụ tạo test và tin ngay kết quả.** Kiểm tra bằng coverage checker độc lập và review các constraint quan trọng.

## 20. Checklist review tập test pairwise có ràng buộc

- Mục tiêu kiểm thử và requirement đã rõ chưa?
- Factor có thực sự ảnh hưởng tới hành vi hoặc rủi ro không?
- Level có định nghĩa cụ thể, loại trừ lẫn nhau và tái lập được không?
- Constraint có nguồn requirement, owner và version không?
- Constraint có mâu thuẫn hoặc quá rộng không?
- Các tổ hợp hợp lệ và không hợp lệ đã được phân biệt chưa?
- Feasible pairs có được suy ra từ cấu hình hợp lệ không?
- Tập test có bao phủ mọi feasible pair ít nhất một lần không?
- Có chạy coverage checker độc lập không?
- Có test riêng cho việc từ chối cấu hình vi phạm constraint không?
- Có test 3-way/higher-order theo risk và defect history không?
- Expected result có được xác định theo từng configuration không?
- Fixture và môi trường có cô lập để chạy song song không?
- Test ID, model version, constraint version và evidence có được lưu không?
- Coverage report có nêu rõ phạm vi và giới hạn pairwise không?

## 21. Tự kiểm tra kiến thức

1. Factor và level khác nhau như thế nào?
2. Pairwise coverage yêu cầu điều gì giữa hai factor?
3. Vì sao không nên sinh pairwise không constraint rồi xóa các hàng không hợp lệ?
4. Cặp Privileged + MFA Off trong ví dụ có phải feasible pair không? Vì sao?
5. Tập 5 hàng trong bài thực hành chứng minh điều gì và không chứng minh điều gì?
6. Vì sao cần negative test cho constraint?
7. Khi nào nên bổ sung 3-way test?
8. Vì sao cần chạy coverage checker độc lập với generator?

**Gợi ý trả lời:**

1. Factor là yếu tố cấu hình; level là giá trị cụ thể mà factor có thể nhận.
2. Mọi cặp level khả thi giữa mỗi cặp factor phải xuất hiện ít nhất một lần trong tập test.
3. Vì xóa hàng có thể làm mất các cặp khả thi; kết quả sau lọc có thể không còn pairwise.
4. Không. Constraint quy định Privileged bắt buộc MFA On, nên cặp Privileged-Off không thể xuất hiện trong cấu hình hợp lệ.
5. Chứng minh mọi feasible pair trong mô hình 4 factor và constraint đã nêu được phủ; không chứng minh mọi tổ hợp 4-way hoặc mọi lỗi cấu hình đều được phát hiện.
6. Vì valid pairwise set chỉ chứa cấu hình hợp lệ; cần xác minh hệ thống từ chối cấu hình sai theo rule.
7. Khi có risk, defect history hoặc kiến trúc cho thấy tương tác ba yếu tố có thể gây lỗi.
8. Để tránh generator và checker dùng chung lỗi diễn giải constraint rồi cùng báo coverage đạt sai.

## 22. Ghi nhớ khi tạo tập test cấu hình bằng pairwise có ràng buộc

- Xác định factor và level từ requirement, compatibility và risk.
- Mô hình hóa constraint rõ ràng, có nguồn truy vết và owner.
- Chỉ yêu cầu phủ các feasible pairs xuất hiện trong cấu hình hợp lệ.
- Không lọc hàng sau khi sinh mà bỏ qua việc kiểm tra coverage lại.
- Valid pairwise và negative constraint tests là hai mục tiêu riêng.
- Tập covering set phải được xác minh bằng coverage checker độc lập.
- Pairwise không thay thế higher-order hoặc risk-based testing.
- Mỗi configuration cần expected result, fixture, môi trường và evidence riêng.
- Version hóa factor model và constraint set để có thể tái lập.
- Báo cáo 100% pairwise chỉ trong phạm vi mô hình và strength đã định nghĩa.
