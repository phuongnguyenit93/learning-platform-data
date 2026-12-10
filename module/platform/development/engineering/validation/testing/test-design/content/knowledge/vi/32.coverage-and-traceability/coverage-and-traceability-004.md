# Đối chiếu bao phủ lớp, biên, quy tắc, trạng thái và cấu trúc mã

Một bộ test có thể chạy hàng nghìn lần mà vẫn bỏ sót một quy tắc nghiệp vụ quan trọng. Ngược lại, một bộ test nhỏ hơn có thể cung cấp bằng chứng tốt nếu từng test được chọn để bao phủ đúng các lớp dữ liệu, giá trị biên, tổ hợp điều kiện, chuyển trạng thái và nhánh xử lý có rủi ro. Vì vậy, đánh giá độ bao phủ không nên chỉ đếm số test hoặc nhìn một con số phần trăm duy nhất.

Thiết kế test cần trả lời được năm câu hỏi:

1. Các nhóm đầu vào hợp lệ và không hợp lệ đã được đại diện chưa?
2. Những giá trị tại ranh giới của quy tắc đã được kiểm tra chưa?
3. Mỗi quy tắc nghiệp vụ và tổ hợp điều kiện quan trọng đã có test chưa?
4. Các trạng thái và chuyển trạng thái được phép/không được phép đã được kiểm tra chưa?
5. Những nhánh, điều kiện và đường dữ liệu quan trọng trong mã đã được thực thi chưa?

Sau đó cần liên kết từng mục tiêu bao phủ với requirement, test case, dữ liệu, kết quả chạy và bằng chứng. Việc đối chiếu này giúp phát hiện lỗ hổng, đánh giá tác động khi yêu cầu thay đổi và giải thích rõ phần nào đã được kiểm tra.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này trình bày cách lập bản đồ bao phủ giữa phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và cấu trúc mã. Một ví dụ xuyên suốt về đổi coupon trong đơn hàng sẽ minh họa cách cùng một test case đóng góp cho nhiều mục tiêu bao phủ mà vẫn giữ được truy vết rõ ràng.

## 1. Phân biệt các loại bao phủ

“Coverage” có thể chỉ nhiều loại bằng chứng khác nhau. Trước khi tính phần trăm, cần xác định rõ đang đo điều gì và mẫu số được lấy từ đâu.

| Loại bao phủ | Câu hỏi được trả lời | Đối tượng được đếm |
|---|---|---|
| Bao phủ yêu cầu | Yêu cầu nào đã có test? | Requirement hoặc acceptance criterion |
| Bao phủ lớp tương đương | Mỗi nhóm đầu vào có đại diện chưa? | Lớp hợp lệ/không hợp lệ |
| Bao phủ giá trị biên | Ranh giới và vùng sát ranh giới đã được kiểm tra chưa? | Điểm biên và điểm lân cận |
| Bao phủ quy tắc | Mỗi quy tắc và kết quả quyết định có test chưa? | Rule, điều kiện và action |
| Bao phủ trạng thái | Các trạng thái và chuyển đổi có được kiểm tra chưa? | State, transition, transition pair |
| Bao phủ cấu trúc mã | Mã được thực thi đến mức nào? | Statement, branch, condition, path, data flow |
| Bao phủ rủi ro | Rủi ro quan trọng đã có bằng chứng đủ mạnh chưa? | Risk item và biện pháp kiểm soát |

Các loại bao phủ bổ sung cho nhau. Ví dụ, một test kiểm tra coupon hết hạn có thể bao phủ một lớp tương đương, một quy tắc từ chối và một nhánh expired trong mã. Nhưng test đó không chứng minh lớp coupon đã dùng hoặc chuyển trạng thái AVAILABLE sang REDEEMED hoạt động đúng.

Không cộng các tỷ lệ khác loại thành một tỷ lệ tổng nếu chưa định nghĩa mô hình trọng số có ý nghĩa. 100% statement coverage không có nghĩa 100% requirement coverage; 100% requirement coverage cũng không có nghĩa mọi nhánh mã đã được thực thi.

## 2. Bắt đầu từ mô hình yêu cầu có thể truy vết

Mỗi mục tiêu bao phủ cần có một định danh ổn định. Có thể dùng các loại ID:

- Tiền tố **REQ-**: yêu cầu hoặc acceptance criterion.
- Tiền tố **PART-**: lớp tương đương.
- Tiền tố **BVA-**: giá trị biên.
- Tiền tố **RULE-**: quy tắc hoặc dòng bảng quyết định.
- Tiền tố **STATE-**: trạng thái.
- Tiền tố **TRANS-**: chuyển trạng thái.
- Tiền tố **CODE-**: nhánh, điều kiện hoặc vùng mã cần xác minh.
- Tiền tố **TC-**: test case.
- Tiền tố **RISK-**: rủi ro.

ID nên ngắn, duy nhất trong phạm vi dự án và không phụ thuộc số dòng code. Không nên dùng tên file hoặc số dòng làm định danh duy nhất vì refactor sẽ làm mất liên kết.

### Ví dụ yêu cầu

Giả sử hệ thống thương mại điện tử có chức năng đổi coupon:

| Requirement ID | Yêu cầu |
|---|---|
| REQ-CPN-01 | Chỉ tài khoản đang hoạt động mới được đổi coupon |
| REQ-CPN-02 | Coupon phải thuộc về tài khoản đang đăng nhập |
| REQ-CPN-03 | Coupon phải ở trạng thái AVAILABLE và chưa hết hạn |
| REQ-CPN-04 | Tổng đơn phải đạt mức chi tiêu tối thiểu của coupon |
| REQ-CPN-05 | Một coupon chỉ được đổi thành công một lần |
| REQ-CPN-06 | Khi đổi thành công, coupon chuyển sang REDEEMED và giảm giá được áp dụng đúng |
| REQ-CPN-07 | Khi điều kiện không đạt, coupon không bị thay đổi trạng thái và đơn không nhận giảm giá |

Yêu cầu phải được làm rõ trước khi tạo test. Ví dụ “hết hạn” được xác định theo múi giờ nào? Coupon hết hạn vào thời điểm expiresAt hay chỉ hết hạn sau thời điểm đó? Mức chi tiêu tối thiểu có bao gồm giá trị đúng bằng ngưỡng không? Các câu hỏi này quyết định lớp và điểm biên cần kiểm tra.

### Ghi lại giả định đã được xác nhận

Trong ví dụ này, giả định nghiệp vụ đã được xác nhận như sau:

- orderTotal là tổng tiền đủ điều kiện tính coupon, tính bằng đơn vị tiền nhỏ nhất và không âm.
- minSpend là ngưỡng bao gồm: orderTotal lớn hơn hoặc bằng minSpend.
- expiresAt là thời điểm hết hạn; coupon chỉ hợp lệ khi now nhỏ hơn expiresAt.
- Coupon thuộc đúng tài khoản.
- Trạng thái ban đầu hợp lệ là AVAILABLE.
- Khi đổi thành công, coupon chuyển sang REDEEMED.
- Các thao tác thất bại không thay đổi trạng thái coupon hoặc số tiền đơn.

Nếu chính sách thực tế khác, phải thay expected result và dữ liệu tương ứng. Không dùng ví dụ minh họa để tự quyết định quy tắc sản phẩm.

## 3. Lập bản đồ lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các nhóm mà hệ thống được kỳ vọng xử lý giống nhau. Thay vì kiểm tra mọi giá trị, chọn một hoặc nhiều đại diện có lý do từ mỗi lớp.

### Lớp của tổng tiền đơn hàng

Giả sử coupon yêu cầu tổng đơn ít nhất 300.000 đồng.

| Partition ID | Lớp | Điều kiện | Kết quả |
|---|---|---|---|
| PART-AMT-01 | Dưới ngưỡng | orderTotal nhỏ hơn 300000 | Từ chối coupon |
| PART-AMT-02 | Đạt ngưỡng | orderTotal lớn hơn hoặc bằng 300000 | Tiếp tục kiểm tra điều kiện khác |
| PART-AMT-03 | Giá trị âm | orderTotal nhỏ hơn 0 | Từ chối dữ liệu đầu vào |
| PART-AMT-04 | Thiếu giá trị | orderTotal null hoặc không truyền | Validation error |
| PART-AMT-05 | Sai định dạng/overflow | Giá trị không thể biểu diễn theo kiểu tiền hoặc vượt giới hạn | Validation error |

Lưu ý: PART-AMT-02 có thể được tách nhỏ hơn nếu có quy tắc khác ở mức chi tiêu cao, chẳng hạn mức giảm tối đa hoặc giới hạn đơn hàng. Một lớp tương đương chỉ hợp lệ khi mọi giá trị trong lớp có cùng kết quả theo các quy tắc đang xét.

### Lớp của trạng thái coupon

| Partition ID | Lớp | Giá trị | Kết quả |
|---|---|---|---|
| PART-STS-01 | Có thể đổi | AVAILABLE | Tiếp tục kiểm tra |
| PART-STS-02 | Đã đổi | REDEEMED | Từ chối |
| PART-STS-03 | Hết hạn | EXPIRED | Từ chối |
| PART-STS-04 | Bị thu hồi | REVOKED | Từ chối |
| PART-STS-05 | Không xác định | Giá trị ngoài enum/null | Validation hoặc lỗi dữ liệu theo contract |

### Lớp của tài khoản và quyền sở hữu

| Partition ID | Thuộc tính | Lớp | Kết quả |
|---|---|---|---|
| PART-ACC-01 | Trạng thái tài khoản | ACTIVE | Tiếp tục |
| PART-ACC-02 | Trạng thái tài khoản | LOCKED/SUSPENDED | Từ chối |
| PART-ACC-03 | Trạng thái tài khoản | CLOSED | Từ chối |
| PART-OWN-01 | Chủ sở hữu coupon | Trùng tài khoản hiện tại | Tiếp tục |
| PART-OWN-02 | Chủ sở hữu coupon | Thuộc tài khoản khác | Từ chối |
| PART-OWN-03 | Chủ sở hữu coupon | Không có hoặc không xác định | Từ chối theo contract |

### Chọn đại diện cho từng lớp

Một test đại diện nên:

- Nằm rõ ràng bên trong lớp, trừ khi mục tiêu chính là kiểm tra biên.
- Không vô tình đồng thời chạm một ranh giới chưa được định nghĩa.
- Có expected result gắn với yêu cầu.
- Có dữ liệu độc lập hoặc trạng thái được reset để test không ảnh hưởng lẫn nhau.

Ví dụ orderTotal = 250000 đại diện lớp dưới ngưỡng; orderTotal = 350000 đại diện lớp đạt ngưỡng. Giá trị 300000 dành cho test biên, dù nó cũng thuộc lớp đạt ngưỡng.

## 4. Lập bản đồ giá trị biên

Lỗi thường tập trung tại nơi điều kiện đổi từ đúng sang sai. Với ngưỡng 300.000 đồng và điều kiện orderTotal lớn hơn hoặc bằng 300000, cần kiểm tra:

| Boundary ID | Giá trị | Vùng | Expected result |
|---|---:|---|---|
| BVA-AMT-01 | 299.999 | Ngay dưới ngưỡng | Từ chối |
| BVA-AMT-02 | 300.000 | Đúng ngưỡng | Được qua điều kiện mức chi tiêu |
| BVA-AMT-03 | 300.001 | Ngay trên ngưỡng | Được qua điều kiện mức chi tiêu |

Nếu miền dữ liệu có giá trị tối thiểu 0, cần kiểm tra thêm:

| Boundary ID | Giá trị | Expected result |
|---|---:|---|
| BVA-AMT-04 | -1 | Từ chối |
| BVA-AMT-05 | 0 | Hợp lệ về kiểu/miền nhưng không đạt minSpend |
| BVA-AMT-06 | 1 | Hợp lệ về kiểu/miền nhưng không đạt minSpend |

Nếu có giới hạn trên MAX_ORDER_TOTAL, kiểm tra MAX-1, MAX, MAX+1, đồng thời xác minh kiểu số không overflow.

### Biên thời gian

Với điều kiện coupon hợp lệ khi now nhỏ hơn expiresAt:

| Boundary ID | now | Expected result |
|---|---|---|
| BVA-TIME-01 | expiresAt trừ 1 ms | Chưa hết hạn |
| BVA-TIME-02 | expiresAt | Đã hết hạn theo quy tắc nghiêm ngặt |
| BVA-TIME-03 | expiresAt cộng 1 ms | Đã hết hạn |

Nếu hệ thống lưu thời gian với độ chính xác giây hoặc microsecond, phải chọn độ lệch theo độ chính xác thực tế. Không tạo test -1 ms nếu dữ liệu được làm tròn đến giây mà không hiểu cách so sánh.

### Biên không phải lúc nào cũng là số

Biên có thể là:

- Thời điểm bắt đầu/kết thúc hiệu lực.
- Độ dài chuỗi tối thiểu/tối đa.
- Số lần retry còn lại.
- Số phần tử trang cuối.
- Số lượng tối đa trong giỏ.
- Trạng thái trước/sau một sự kiện.
- Kích thước tệp hoặc giới hạn payload.

Với mỗi biên, ghi rõ toán tử so sánh (<, <=, >, >=) và đơn vị đo. Điều này giúp expected result không mơ hồ.

## 5. Lập bản đồ quy tắc bằng bảng quyết định

Khi kết quả phụ thuộc nhiều điều kiện kết hợp, bảng quyết định giúp liệt kê các quy tắc thay vì chỉ kiểm tra từng input riêng lẻ.

Với chức năng đổi coupon, các điều kiện cốt lõi:

- C1: tài khoản đang ACTIVE?
- C2: coupon thuộc tài khoản hiện tại?
- C3: coupon đang AVAILABLE?
- C4: thời điểm hiện tại trước expiresAt?
- C5: tổng đơn đạt minSpend?

Hành động:

- A1: cho đổi, áp dụng giảm giá và chuyển coupon sang REDEEMED.
- A2: từ chối, giữ nguyên trạng thái và số tiền đơn.

### Bảng quyết định rút gọn

| Rule | C1 ACTIVE | C2 Owner match | C3 AVAILABLE | C4 Chưa hết hạn | C5 Đạt minSpend | Action |
|---|---|---|---|---|---|---|
| RULE-CPN-01 | Y | Y | Y | Y | Y | A1 |
| RULE-CPN-02 | N | - | - | - | - | A2 |
| RULE-CPN-03 | Y | N | - | - | - | A2 |
| RULE-CPN-04 | Y | Y | N | - | - | A2 |
| RULE-CPN-05 | Y | Y | Y | N | - | A2 |
| RULE-CPN-06 | Y | Y | Y | Y | N | A2 |

Dấu - có nghĩa điều kiện không ảnh hưởng đến kết quả của rule đó vì một điều kiện trước đã đủ để từ chối. Khi thứ tự kiểm tra trong code có ý nghĩa, test cấu trúc có thể cần xác minh điều kiện sau không được đánh giá trong một số trường hợp, ví dụ không truy cập dữ liệu coupon khi tài khoản đã bị khóa.

### Phân biệt rule coverage và condition coverage

Rule coverage kiểm tra từng quy tắc/hàng trong bảng quyết định. Condition coverage kiểm tra mỗi điều kiện nhận cả giá trị đúng và sai trong các lần thực thi.

Một bộ test có thể bao phủ mọi điều kiện true/false nhưng vẫn bỏ sót một tổ hợp rule quan trọng. Ngược lại, một số rule có thể không khả thi hoặc dư thừa do điều kiện ưu tiên. Cần ghi rõ các rule đã gộp, loại bỏ hoặc không thể thực hiện và lý do.

### Test case đại diện cho từng rule

| Test ID | Rule | Dữ liệu chính | Expected result |
|---|---|---|---|
| TC-CPN-01 | RULE-CPN-01 | ACTIVE, đúng chủ, AVAILABLE, còn hạn, đơn đạt ngưỡng | Đổi thành công, áp dụng giảm giá, trạng thái REDEEMED |
| TC-CPN-02 | RULE-CPN-02 | Tài khoản LOCKED, các điều kiện khác đúng | Từ chối, coupon giữ nguyên |
| TC-CPN-03 | RULE-CPN-03 | Chủ sở hữu khác, các điều kiện khác đúng | Từ chối, không lộ thông tin coupon của tài khoản khác |
| TC-CPN-04 | RULE-CPN-04 | Coupon đã REDEEMED | Từ chối, không áp dụng giảm giá lần nữa |
| TC-CPN-05 | RULE-CPN-05 | now bằng expiresAt | Từ chối vì đã hết hạn |
| TC-CPN-06 | RULE-CPN-06 | Đơn dưới minSpend | Từ chối, trạng thái không đổi |

Một test có thể kiểm tra nhiều điều kiện cùng lúc, nhưng để xác định nguyên nhân thất bại nên có test cô lập từng điều kiện từ chối. Có thể bổ sung test kết hợp để xác minh thứ tự ưu tiên và hành vi bảo mật.

## 6. Lập bản đồ trạng thái và chuyển trạng thái

Phân lớp tương đương thường xem trạng thái như một giá trị đầu vào. Mô hình trạng thái bổ sung câu hỏi: hệ thống đi tới trạng thái đó bằng sự kiện nào, từ trạng thái nào và có được phép thực hiện hành động tiếp theo không?

### Mô hình trạng thái coupon

Các trạng thái:

- CREATED: coupon được tạo nhưng chưa sẵn sàng sử dụng.
- AVAILABLE: coupon có thể đổi nếu các điều kiện khác thỏa mãn.
- REDEEMED: coupon đã đổi thành công.
- EXPIRED: coupon đã hết hạn.
- REVOKED: coupon bị thu hồi.

| State ID | Trạng thái | Ý nghĩa |
|---|---|---|
| STATE-CPN-01 | CREATED | Đã tạo, chưa phát hành |
| STATE-CPN-02 | AVAILABLE | Được phép xét đổi |
| STATE-CPN-03 | REDEEMED | Đã đổi thành công |
| STATE-CPN-04 | EXPIRED | Đã hết hạn |
| STATE-CPN-05 | REVOKED | Đã bị thu hồi |

Các chuyển đổi chính:

| Transition ID | Từ trạng thái | Sự kiện/điều kiện | Đến trạng thái |
|---|---|---|---|
| TRANS-CPN-01 | CREATED | Phát hành coupon | AVAILABLE |
| TRANS-CPN-02 | AVAILABLE | Đổi thành công trước hạn | REDEEMED |
| TRANS-CPN-03 | AVAILABLE | Đến thời điểm hết hạn | EXPIRED |
| TRANS-CPN-04 | CREATED hoặc AVAILABLE | Thu hồi | REVOKED |

Các chuyển đổi không hợp lệ:

- REDEEMED sang AVAILABLE nếu không có quy trình hoàn tác được định nghĩa.
- EXPIRED sang REDEEMED.
- REVOKED sang REDEEMED.
- REDEEMED sang REDEEMED do request lặp nếu hợp đồng yêu cầu từ chối lần thứ hai.

Không phải mọi cặp trạng thái đều cần một test riêng nếu chúng không thể xảy ra hoặc không có ý nghĩa. Hãy phân loại chuyển đổi được phép, bị cấm, không thể đạt tới và phụ thuộc vai trò.

### Coverage của mô hình trạng thái

| Mức bao phủ | Điều cần đạt |
|---|---|
| State coverage | Mỗi trạng thái được truy cập ít nhất một lần |
| Transition coverage | Mỗi chuyển đổi được phép được thực hiện ít nhất một lần |
| Invalid transition coverage | Các chuyển đổi bị cấm quan trọng được thử và bị từ chối |
| Transition-pair coverage | Các cặp chuyển đổi liên tiếp quan trọng được kiểm tra |
| Path coverage | Các chuỗi chuyển đổi được chọn theo rủi ro hoặc độ dài giới hạn |

State coverage không đồng nghĩa transition coverage. Test có thể chạm mọi trạng thái nhưng bỏ qua một chuyển đổi cụ thể. Transition coverage cũng không bảo đảm mọi chuỗi sự kiện dài đều đúng.

### Test case trạng thái

| Test ID | Chuỗi | Expected result |
|---|---|---|
| TC-STATE-01 | CREATED -> AVAILABLE | Coupon được phát hành và có thể được xét đổi |
| TC-STATE-02 | AVAILABLE -> REDEEMED | Đổi thành công, chỉ ghi nhận một lần |
| TC-STATE-03 | AVAILABLE -> EXPIRED | Không thể đổi sau hạn |
| TC-STATE-04 | AVAILABLE -> REVOKED | Từ chối đổi |
| TC-STATE-05 | REDEEMED -> request retry | Không tạo giảm giá hoặc giao dịch đổi thứ hai |
| TC-STATE-06 | EXPIRED -> REDEEMED | Chuyển trạng thái bị từ chối |

## 7. Lập bản đồ cấu trúc mã

Bao phủ cấu trúc mã cung cấp bằng chứng rằng các phần mã đã được thực thi. Nó hữu ích để phát hiện code chưa chạy, nhưng không chứng minh test đã xác minh đúng kết quả nghiệp vụ.

### Statement coverage

Statement coverage đo số câu lệnh có thể thực thi đã được chạy ít nhất một lần.

\[
\text{Statement Coverage} =
\frac{\text{Statements executed}}{\text{Executable statements}} \times 100\%
\]

Một dòng có thể chứa nhiều câu lệnh; công cụ có thể đo ở mức bytecode hoặc source mapping. Khi báo cáo, dùng định nghĩa của công cụ đang chạy.

### Branch/decision coverage

Branch coverage kiểm tra các nhánh của quyết định, thường gồm cả kết quả true và false. Với if, điều này có nghĩa phải chạy cả đường vào thân if và đường bỏ qua thân if.

\[
\text{Branch Coverage} =
\frac{\text{Branches executed}}{\text{Branches identified}} \times 100\%
\]

100% branch coverage không đồng nghĩa mọi tổ hợp điều kiện đã được kiểm tra.

### Condition coverage

Condition coverage yêu cầu từng điều kiện Boolean thành phần nhận cả true và false ít nhất một lần.

Ví dụ:

~~~java
if (accountActive && ownerMatches && couponAvailable) {
    redeem();
}
~~~

Các điều kiện là accountActive, ownerMatches và couponAvailable. Một test chỉ làm cả ba true và một test làm cả ba false có thể chưa chứng minh từng điều kiện độc lập nhận đủ hai giá trị, tùy cách short-circuit và cách công cụ đo.

### Multiple Condition Coverage (MCC)

MCC yêu cầu kiểm tra mọi tổ hợp true/false của các điều kiện trong một quyết định. Với n điều kiện Boolean độc lập, có tối đa 2 mũ n tổ hợp. Số lượng tăng nhanh nên MCC có thể đắt hoặc có tổ hợp không thể xảy ra theo ràng buộc nghiệp vụ.

### Modified Condition/Decision Coverage (MC/DC)

MC/DC yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả của quyết định, trong khi các điều kiện khác được giữ phù hợp. MC/DC thường được dùng trong miền có yêu cầu assurance cao. Cần áp dụng đúng định nghĩa và quy trình của tiêu chuẩn dự án; không gọi một bộ test đơn giản là MC/DC nếu chưa chứng minh tính độc lập.

### Path coverage

Path coverage xem xét các đường đi qua mã. Với vòng lặp, đệ quy và nhiều nhánh, số đường có thể vô hạn hoặc tăng theo cấp số nhân. Thực tế thường chọn đường đi quan trọng, giới hạn số vòng lặp hoặc dùng coverage criteria yếu hơn có mục tiêu rõ.

### Function/method coverage

Function coverage cho biết phương thức hoặc hàm nào đã được gọi. Nó hữu ích để tìm hàm hoàn toàn chưa được test, nhưng một lần gọi không chứng minh mọi nhánh bên trong đã chạy.

## 8. Ví dụ cấu trúc mã cho chức năng đổi coupon

Một hàm minh họa:

~~~java
RedeemResult redeem(
    Account account,
    Coupon coupon,
    Money orderTotal,
    Instant now
) {
    if (!account.isActive()) {
        return RedeemResult.accountInactive();
    }
    if (!coupon.belongsTo(account.id())) {
        return RedeemResult.notEligible();
    }
    if (coupon.status() != CouponStatus.AVAILABLE) {
        return RedeemResult.notAvailable();
    }
    if (!now.isBefore(coupon.expiresAt())) {
        return RedeemResult.expired();
    }
    if (orderTotal.compareTo(coupon.minSpend()) < 0) {
        return RedeemResult.minimumSpendNotMet();
    }

    coupon.markRedeemed(now);
    return RedeemResult.success(coupon.discountFor(orderTotal));
}
~~~

Hàm trên chỉ minh họa logic tuần tự. Trong hệ thống thực, kiểm tra trạng thái và cập nhật coupon cần được bảo vệ nguyên tử để tránh hai request đồng thời cùng đổi một coupon. Test unit cho hàm này không thay thế test tích hợp transaction/locking.

### Bản đồ nhánh mã

| Code ID | Điều kiện/nhánh | Test kích hoạt nhánh từ chối | Test kích hoạt nhánh tiếp tục |
|---|---|---|---|
| CODE-CPN-01 | account không active | TC-CPN-02 | TC-CPN-01 |
| CODE-CPN-02 | coupon không thuộc account | TC-CPN-03 | TC-CPN-01 |
| CODE-CPN-03 | status khác AVAILABLE | TC-CPN-04 | TC-CPN-01 |
| CODE-CPN-04 | now không trước expiresAt | TC-CPN-05 | TC-CPN-01 |
| CODE-CPN-05 | orderTotal nhỏ hơn minSpend | TC-CPN-06 | TC-CPN-01 |
| CODE-CPN-06 | Nhánh thành công | — | TC-CPN-01 |

TC-CPN-01 chạy qua tất cả các điều kiện true và nhánh thành công. Mỗi test từ chối kích hoạt một nhánh false cụ thể. Bộ test này có thể đạt branch coverage cho các nhánh trong hàm, nếu các nhánh đó đều được công cụ nhận diện và test chạy qua đúng code path.

### Branch coverage chưa đủ cho condition coverage

Nếu viết điều kiện gộp:

~~~java
if (account.isActive()
        && coupon.belongsTo(account.id())
        && coupon.status() == CouponStatus.AVAILABLE) {
    redeem();
}
~~~

Short-circuit khiến các điều kiện phía sau có thể không được đánh giá khi điều kiện trước là false. Một test làm account.isActive() false không chứng minh ownerMatches hoặc couponAvailable false. Cần thiết kế dữ liệu để từng điều kiện có thể ảnh hưởng độc lập tới kết quả, hoặc dùng cấu trúc code tách nhánh để kết quả dễ truy vết.

### Mẫu MC/DC cho ba điều kiện

Với quyết định A AND B AND C, một tập test cơ bản để chứng minh mỗi điều kiện độc lập làm đổi kết quả có thể gồm:

| Test | A | B | C | Kết quả |
|---|---|---|---|---|
| MCDC-01 | T | T | T | T |
| MCDC-02 | F | T | T | F |
| MCDC-03 | T | F | T | F |
| MCDC-04 | T | T | F | F |

Các cặp 01/02, 01/03 và 01/04 lần lượt cho thấy A, B và C có thể làm thay đổi kết quả trong khi hai điều kiện còn lại giữ true. Đây là minh họa dạng independence pair; dự án cần xét ngữ nghĩa short-circuit, khả năng tạo dữ liệu và quy tắc MC/DC áp dụng.

## 9. Bao phủ luồng dữ liệu: definition-use

Một lỗi có thể xuất hiện khi giá trị được gán ở nơi này nhưng dùng sai ở nơi khác. Data-flow coverage theo dõi các định nghĩa (definition) và điểm sử dụng (use) của biến.

Các khái niệm:

- **Definition:** nơi biến nhận giá trị, ví dụ discount được khởi tạo bằng 0.
- **Use:** nơi giá trị được đọc, ví dụ tính finalTotal.
- **Def-use pair:** cặp định nghĩa và sử dụng cần có đường đi giữa chúng.
- **Kill/redefinition:** một phép gán mới thay thế giá trị cũ.

Với coupon, cần xác minh:

- minSpend được đọc từ coupon đúng tài khoản.
- expiresAt được so sánh với cùng nguồn thời gian được kiểm soát.
- discount được tính từ đúng orderTotal và policy.
- finalTotal dùng discount đã được xác thực.
- Khi điều kiện thất bại, giá trị giảm giá không bị giữ lại từ lần tính trước.

Ví dụ test hồi quy:

1. Đơn A đủ điều kiện, nhận discount 50.000.
2. Tạo đơn B không đủ điều kiện trên cùng phiên hoặc cùng service instance.
3. Xác minh đơn B không nhận lại discount của đơn A.

Test này có thể phát hiện trạng thái mutable bị giữ giữa các request. Chỉ kiểm tra từng request trên một instance mới có thể bỏ sót lỗi đó.

## 10. Bao phủ tổ hợp giữa các chiều

Mỗi kỹ thuật xem một chiều của bài toán. Nhiều lỗi chỉ xuất hiện khi các chiều tương tác.

Ví dụ:

- Coupon còn hạn nhưng đã REDEEMED.
- Coupon AVAILABLE nhưng tài khoản LOCKED.
- Tổng đơn đúng ngưỡng nhưng coupon thuộc người khác.
- Coupon thuộc đúng người và còn hạn nhưng request tới đúng thời điểm hết hạn.
- Coupon được đổi thành công rồi request retry.

### Ma trận tương tác

| Test ID | Account | Owner | Coupon state | Time | Order total | Mục tiêu chính |
|---|---|---|---|---|---:|---|
| TC-X-01 | ACTIVE | Match | AVAILABLE | Trước hạn | Đúng ngưỡng | Luồng thành công |
| TC-X-02 | LOCKED | Match | AVAILABLE | Trước hạn | Đạt ngưỡng | Ưu tiên từ chối tài khoản |
| TC-X-03 | ACTIVE | Mismatch | AVAILABLE | Trước hạn | Đạt ngưỡng | Quyền sở hữu |
| TC-X-04 | ACTIVE | Match | REDEEMED | Trước hạn | Đạt ngưỡng | Trạng thái đã dùng |
| TC-X-05 | ACTIVE | Match | AVAILABLE | Đúng hạn | Đạt ngưỡng | Biên thời gian |
| TC-X-06 | ACTIVE | Match | AVAILABLE | Trước hạn | Ngay dưới ngưỡng | Biên số tiền |
| TC-X-07 | ACTIVE | Match | AVAILABLE | Trước hạn | Ngay trên ngưỡng | Biên số tiền |

Không nhất thiết phải kiểm tra toàn bộ tích Descartes của mọi biến. Với nhiều điều kiện, số tổ hợp tăng nhanh. Có thể dùng bảng quyết định để chọn tổ hợp có ý nghĩa, pairwise để giảm số lượng cho tương tác tham số ít rủi ro và test exhaustive cho quy tắc an toàn cao hoặc miền nhỏ.

### Pairwise không thay thế rule coverage

Pairwise bảo đảm mỗi cặp giá trị của các tham số xuất hiện ít nhất một lần trong bộ test. Nó hữu ích khi nhiều tham số có thể tương tác, nhưng không bảo đảm mọi tổ hợp ba hoặc nhiều điều kiện được kiểm tra. Nếu một quy tắc nghiệp vụ phụ thuộc đồng thời ba điều kiện, cần test trực tiếp quy tắc đó.

## 11. Tạo ma trận tổng hợp bao phủ

Ma trận tổng hợp đặt các mục tiêu bao phủ ở hàng và test case ở cột. Dấu X thể hiện test có đóng góp vào mục tiêu tương ứng. Có thể dùng ma trận này để nhìn khoảng trống và phát hiện test dư thừa.

### Ví dụ ma trận

| Coverage target | TC-01 | TC-02 | TC-03 | TC-04 | TC-05 | TC-06 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| PART-AMT-01: dưới ngưỡng | | | | | | X |
| PART-AMT-02: đạt ngưỡng | X | X | X | X | X | |
| BVA-AMT-01: ngưỡng - 1 | | | | | | X |
| BVA-AMT-02: đúng ngưỡng | X | | | | | |
| BVA-AMT-03: ngưỡng + 1 | | | | | | |
| RULE-CPN-01: đủ điều kiện | X | | | | | |
| RULE-CPN-02: tài khoản không active | | X | | | | |
| RULE-CPN-03: sai chủ sở hữu | | | X | | | |
| RULE-CPN-04: coupon đã dùng | | | | X | | |
| RULE-CPN-05: hết hạn | | | | | X | |
| CODE-CPN-06: nhánh thành công | X | | | | | |

Ma trận rút gọn chỉ minh họa. Trước khi phát hành bộ test, cần bổ sung test đúng ngưỡng + 1, trạng thái chuyển đổi, invalid transition và các nhánh dữ liệu liên quan. Không đánh dấu X nếu test chỉ vô tình chạy qua code mà không có assertion kiểm tra mục tiêu đó.

### Ma trận có thể mở rộng theo cột

Một ma trận thực tế có thể có các cột:

- Coverage ID.
- Loại coverage.
- Requirement ID.
- Mô tả mục tiêu.
- Mức rủi ro.
- Test case ID.
- Test run/build.
- Kết quả gần nhất.
- Bằng chứng.
- Trạng thái gap hoặc waiver.

Ma trận cần được tạo từ nguồn dữ liệu quản lý test hoặc repository có kiểm soát phiên bản nếu dự án lớn. Tránh duy trì thủ công nhiều bảng trùng nhau mà không có quy trình đồng bộ.

## 12. Định nghĩa và tính tỷ lệ bao phủ

Tỷ lệ chỉ có ý nghĩa khi mẫu số xác định và các mục được đếm cùng loại.

### Bao phủ requirement

\[
\text{Requirement Coverage} =
\frac{\text{Requirements có ít nhất một test phù hợp}}
{\text{Requirements trong phạm vi}} \times 100\%
\]

Nếu requirement có nhiều acceptance criteria độc lập, nên đo ở cấp criterion thay vì coi cả requirement đã được bao phủ chỉ vì có một test.

### Bao phủ lớp tương đương

\[
\text{Partition Coverage} =
\frac{\text{Lớp đã có test đại diện}}
{\text{Lớp trong phạm vi}} \times 100\%
\]

Lớp không áp dụng hoặc không thể đạt cần được ghi rõ lý do, không âm thầm loại khỏi mẫu số.

### Bao phủ giá trị biên

\[
\text{Boundary Coverage} =
\frac{\text{Điểm biên bắt buộc đã được kiểm tra}}
{\text{Điểm biên bắt buộc}} \times 100\%
\]

Định nghĩa điểm biên theo chiến lược đã chọn: hai giá trị sát ranh giới, ba giá trị dưới/đúng/trên, hoặc nhiều điểm cho miền rời rạc. Không trộn các định nghĩa trong cùng báo cáo.

### Bao phủ rule và transition

\[
\text{Rule Coverage} =
\frac{\text{Rules đã được kiểm tra}}
{\text{Rules khả thi trong phạm vi}} \times 100\%
\]

\[
\text{Transition Coverage} =
\frac{\text{Transitions đã được thực thi}}
{\text{Transitions được mô hình hóa}} \times 100\%
\]

Có thể báo riêng valid transition và invalid transition coverage. Hai loại này có mục tiêu khác nhau.

### Bao phủ cấu trúc mã

Tính theo báo cáo của công cụ tương ứng, ví dụ statement, branch hoặc condition coverage. Cần ghi:

- Công cụ và phiên bản.
- Commit/build được đo.
- Phạm vi source được đưa vào.
- Generated code hoặc code loại trừ.
- Test suite nào đã chạy.
- Coverage criterion được báo cáo.

Không so sánh trực tiếp phần trăm từ hai công cụ nếu cách đếm và phạm vi khác nhau.

## 13. Đọc coverage report để tìm lỗ hổng

Coverage report có thể cho biết:

- File hoặc package chưa được thực thi.
- Dòng hoặc statement chưa chạy.
- Nhánh true/false còn thiếu.
- Điều kiện chưa nhận đủ giá trị.
- Phương thức chưa được gọi.

Khi thấy vùng chưa được cover, không nên lập tức thêm test chỉ để tăng tỷ lệ. Trước tiên hãy hỏi:

1. Code đó thuộc requirement nào?
2. Có thể đạt tới trong cấu hình sản phẩm không?
3. Có input hoặc trạng thái nào chưa được mô hình hóa?
4. Đó là nhánh xử lý lỗi, fallback hay code không còn dùng?
5. Có thể tạo test ổn định ở unit/component/integration không?
6. Nếu không thể test, lý do và rủi ro được ghi nhận ở đâu?

### Unreachable và dead code

Một nhánh có thể không thể đạt tới do điều kiện trước đó, cấu hình hoặc ràng buộc miền dữ liệu. Cần phân biệt:

- **Unreachable theo thiết kế:** có bằng chứng rằng không thể xảy ra trong cấu hình được hỗ trợ.
- **Dead code:** code không còn được sử dụng hoặc không còn ý nghĩa.
- **Test gap:** có thể xảy ra nhưng chưa có test tạo điều kiện.
- **Environment gap:** cần dependency hoặc cấu hình chưa có trong môi trường test.

Không loại code khỏi coverage chỉ để tăng phần trăm. Mọi exclusion cần lý do, phạm vi và phê duyệt theo quy trình.

## 14. Một test đóng góp cho nhiều mục tiêu bao phủ

Một test case có thể đồng thời đóng góp vào nhiều chiều. Điều này không có nghĩa test case có thể thay thế tất cả test khác.

Ví dụ TC-CPN-01 với:

- Account ACTIVE.
- Coupon thuộc đúng account.
- Status AVAILABLE.
- now = expiresAt trừ 1 ms.
- orderTotal = minSpend.

Test này có thể bao phủ:

- PART-ACC-01: account ACTIVE.
- PART-OWN-01: đúng chủ.
- PART-STS-01: AVAILABLE.
- BVA-TIME-01: ngay trước hạn.
- BVA-AMT-02: đúng ngưỡng.
- RULE-CPN-01: tất cả điều kiện đúng.
- TRANS-CPN-02: AVAILABLE sang REDEEMED.
- CODE-CPN-06: nhánh thành công.

Nhưng TC-CPN-01 không kiểm tra lớp tài khoản LOCKED, coupon REDEEMED, đơn dưới ngưỡng hoặc nhánh từ chối. Một test nhiều mục tiêu cần có dữ liệu và assertion rõ cho từng mục tiêu được đánh dấu.

## 15. Kiểm tra tính đầy đủ của assertion

Một test có thể thực thi nhánh nhưng không xác minh hành vi. Ví dụ gọi redeem() và chỉ assert response khác null không chứng minh coupon đã chuyển trạng thái đúng.

Với test đổi coupon thành công, có thể cần xác minh:

- Response báo thành công.
- Discount đúng theo chính sách.
- Tổng tiền sau giảm chính xác.
- Coupon chuyển từ AVAILABLE sang REDEEMED.
- Chỉ có một bản ghi redemption.
- Sự kiện được phát đúng một lần theo contract.
- Không có trạng thái trung gian hoặc giao dịch một phần.

Với test thất bại:

- Mã lỗi hoặc kết quả từ chối đúng.
- Coupon vẫn ở trạng thái ban đầu.
- Đơn không nhận discount.
- Không có redemption record.
- Không phát event thành công.

Coverage của code mà không có assertion có thể tạo cảm giác an toàn giả. Hãy đánh giá đồng thời execution coverage và assertion adequacy.

## 16. Kiểm thử transition pair và chuỗi trạng thái

Transition coverage kiểm tra từng cạnh trong mô hình trạng thái. Một số lỗi chỉ xuất hiện khi hai chuyển đổi nối tiếp.

Ví dụ:

- AVAILABLE sang REDEEMED, sau đó nhận request retry.
- AVAILABLE sang REVOKED, sau đó request đổi.
- AVAILABLE sang EXPIRED, sau đó worker xử lý lại.
- CREATED sang AVAILABLE, sau đó thu hồi.

### Transition-pair coverage

Transition-pair coverage yêu cầu các cặp chuyển đổi liên tiếp hợp lệ được thực hiện. Với coupon:

| Pair ID | Chuỗi | Expected result |
|---|---|---|
| PAIR-CPN-01 | CREATED -> AVAILABLE -> REDEEMED | Đổi thành công sau phát hành |
| PAIR-CPN-02 | CREATED -> AVAILABLE -> EXPIRED | Coupon hết hạn trước khi đổi |
| PAIR-CPN-03 | CREATED -> AVAILABLE -> REVOKED | Coupon bị thu hồi và không thể đổi |
| PAIR-CPN-04 | AVAILABLE -> REDEEMED -> retry | Retry không tạo lần đổi thứ hai |

Nếu hệ thống có nhiều trạng thái và sự kiện, số chuỗi có thể lớn. Chọn transition pair theo rủi ro và luồng quan trọng; ghi các cặp không khả thi.

## 17. Bao phủ cấu trúc kết hợp với mô hình dữ liệu

Một nhánh code có thể được thực thi với dữ liệu không đại diện cho lớp quan trọng. Ví dụ nhánh orderTotal nhỏ hơn minSpend chỉ được chạy với orderTotal = 0, nhưng không có test giá trị gần biên. Branch coverage vẫn có thể 100%, trong khi boundary coverage còn thiếu.

Đối chiếu theo nhiều chiều:

| Nhánh code | Lớp dữ liệu | Biên | Rule | Assertion |
|---|---|---|---|---|
| Nhánh từ chối minSpend | Dưới ngưỡng | minSpend - 1 | RULE-CPN-06 | Từ chối, không đổi trạng thái |
| Nhánh chấp nhận minSpend | Đạt ngưỡng | minSpend | RULE-CPN-01 | Tiếp tục và đổi thành công nếu điều kiện khác đúng |
| Nhánh expired | Coupon hết hạn | now = expiresAt | RULE-CPN-05 | Từ chối |
| Nhánh status invalid | REDEEMED/REVOKED | Không áp dụng số học | RULE-CPN-04 | Từ chối |

Nhờ vậy, nhóm biết test nào đang chạy nhánh nhưng chưa chứng minh đúng lớp hoặc biên.

## 18. Thiết kế test để tránh khoảng trống và test trùng

Hai test có thể có cùng đầu vào và expected result nhưng tên khác nhau. Nếu cả hai chỉ bao phủ cùng mục tiêu, bộ test đang trùng lặp.

### Phát hiện khoảng trống

- Coverage target không có test ID.
- Requirement mới chưa được liên kết với test.
- Một lớp tương đương chưa có đại diện.
- Một ranh giới chưa có điểm kiểm tra.
- Một rule chưa có test hoặc chưa được giải thích là không khả thi.
- Một transition được mô hình hóa nhưng chưa thực thi.
- Một nhánh quan trọng chưa được cover.
- Một trạng thái lỗi không có assertion.

### Phát hiện trùng lặp

- Hai test có cùng dữ liệu, thao tác và assertion.
- Test khác tên nhưng kích hoạt cùng một rule và cùng nhánh.
- Nhiều test chỉ thay ID fixture mà không thay đổi mục tiêu.
- Một test đã bao phủ đầy đủ mục tiêu nhưng test khác không thêm bằng chứng.

Trùng lặp không phải lúc nào cũng cần xóa. Test có thể chạy ở tầng khác nhau hoặc xác minh một integration boundary khác. Cần ghi rõ lý do giữ lại.

## 19. Bao phủ rủi ro và quyết định mức test cần thiết

Không phải mọi rule đều cần exhaustive combinations hoặc test ở mọi tầng. Mức test cần dựa trên:

- Tác động khi sai.
- Khả năng xảy ra.
- Khả năng phát hiện lỗi trước khi tới người dùng.
- Mức độ phức tạp của logic.
- Số hệ thống hoặc ranh giới tham gia.
- Chi phí tái hiện và sửa lỗi.

### Ví dụ xếp ưu tiên

| Risk ID | Rủi ro | Tác động | Bằng chứng nên có |
|---|---|---|---|
| RISK-CPN-01 | Đổi coupon hai lần | Thất thoát doanh thu, gian lận | Transition test, concurrency integration, unique constraint |
| RISK-CPN-02 | Sai thời điểm hết hạn | Áp dụng ưu đãi trái chính sách | Boundary test với Clock cố định |
| RISK-CPN-03 | Dùng coupon của tài khoản khác | Rò rỉ dữ liệu, lạm dụng | Rule test, authorization integration |
| RISK-CPN-04 | Tính sai mức giảm | Sai tổng tiền | Boundary và rule test, assertion cho phép tính |
| RISK-CPN-05 | Coupon không đổi trạng thái khi thành công | Có thể đổi lại | State transition và persistence test |

Rủi ro cao thường cần nhiều lớp bằng chứng hơn: unit test cho logic, integration test cho transaction/constraint, và test hồi quy cho luồng nghiệp vụ.

## 20. Dùng mutation testing để đánh giá chất lượng test

Mutation testing thay đổi nhỏ mã nguồn có chủ đích, ví dụ:

- Đổi toán tử >= thành >.
- Đổi && thành ||.
- Xóa một điều kiện.
- Đổi nhánh return.
- Bỏ cập nhật trạng thái.

Sau đó chạy test để xem test có phát hiện thay đổi không.

Nếu đổi orderTotal >= minSpend thành orderTotal > minSpend mà bộ test vẫn pass, có thể test đúng ngưỡng đang thiếu hoặc assertion chưa đủ mạnh.

### Mutation score

\[
\text{Mutation Score} =
\frac{\text{Mutants bị kill}}
{\text{Mutants có thể đánh giá}} \times 100\%
\]

Mutant bị kill khi ít nhất một test thất bại vì thay đổi đó. Mutant sống sót có thể chỉ ra test gap, nhưng cũng có thể là equivalent mutant (thay đổi không làm thay đổi hành vi quan sát được) hoặc code không thể đạt tới.

Mutation testing không thay thế requirement traceability. Một mutant bị kill không tự chứng minh mọi yêu cầu đã được bao phủ.

## 21. Duy trì truy vết khi yêu cầu và mã thay đổi

Truy vết có hai hướng:

- **Forward traceability:** từ requirement đi tới test, dữ liệu, kết quả và code.
- **Backward traceability:** từ test hoặc đoạn mã quay lại requirement/risk giải thích vì sao nó tồn tại.

### Khi requirement thay đổi

1. Xác định requirement ID bị sửa.
2. Tìm partition, boundary, rule và state liên quan.
3. Tìm các test case liên kết.
4. Xác định test data và fixture bị ảnh hưởng.
5. Kiểm tra assertion và expected result.
6. Xác định nhánh mã hoặc API liên quan.
7. Cập nhật test và ma trận bao phủ.
8. Chạy regression theo mức rủi ro.
9. Lưu phiên bản và bằng chứng mới.

### Khi code thay đổi

- Refactor không đổi hành vi: xác minh test vẫn liên kết đúng requirement và coverage.
- Thêm nhánh mới: xác định rule hoặc error path mới.
- Thay đổi điều kiện: xem lại lớp và giá trị biên.
- Thay đổi state model: cập nhật transition matrix.
- Thay đổi persistence: bổ sung integration test.
- Xóa code: xem test hoặc requirement nào trở nên lỗi thời.

Không dùng số dòng code làm liên kết chính. Dùng tên module, class, method, symbol hoặc coverage report theo commit để dễ cập nhật.

## 22. Mẫu ma trận truy vết đầu-cuối

Một bảng truy vết có thể biểu diễn:

| Requirement | Coverage target | Test case | Code target | Risk | Kết quả |
|---|---|---|---|---|---|
| REQ-CPN-01 | PART-ACC-01 | TC-CPN-01 | CODE-CPN-01 true | RISK-CPN-03 | Chưa chạy |
| REQ-CPN-01 | PART-ACC-02 | TC-CPN-02 | CODE-CPN-01 false | RISK-CPN-03 | Chưa chạy |
| REQ-CPN-02 | PART-OWN-01 | TC-CPN-01 | CODE-CPN-02 true | RISK-CPN-03 | Chưa chạy |
| REQ-CPN-02 | PART-OWN-02 | TC-CPN-03 | CODE-CPN-02 false | RISK-CPN-03 | Chưa chạy |
| REQ-CPN-03 | PART-STS-01 | TC-CPN-01 | CODE-CPN-03 true | RISK-CPN-01 | Chưa chạy |
| REQ-CPN-03 | PART-STS-02 | TC-CPN-04 | CODE-CPN-03 false | RISK-CPN-01 | Chưa chạy |
| REQ-CPN-04 | BVA-AMT-02 | TC-CPN-01 | CODE-CPN-05 false | RISK-CPN-04 | Chưa chạy |
| REQ-CPN-04 | BVA-AMT-01 | TC-CPN-06 | CODE-CPN-05 true | RISK-CPN-04 | Chưa chạy |
| REQ-CPN-05 | TRANS-CPN-02 | TC-STATE-02 | CODE-CPN-06 | RISK-CPN-01 | Chưa chạy |
| REQ-CPN-07 | RULE-CPN-02 đến RULE-CPN-06 | TC-CPN-02 đến TC-CPN-06 | CODE-CPN-01 đến CODE-CPN-05 | RISK-CPN-01 đến RISK-CPN-04 | Chưa chạy |

Trạng thái “Chưa chạy” trong ví dụ nhấn mạnh rằng có test được thiết kế chưa đồng nghĩa test đã thực thi. Khi chạy, ghi kết quả theo build/commit và liên kết tới log hoặc báo cáo.

### Quy tắc cập nhật ma trận

- Một coverage target có thể liên kết nhiều test.
- Một test có thể liên kết nhiều coverage target.
- Không đánh dấu mục tiêu là Passed nếu test chưa chạy.
- Không đánh dấu mục tiêu là Covered chỉ vì có tên test; cần kiểm tra dữ liệu và assertion.
- Lưu lý do cho target không khả thi hoặc được miễn.
- Định kỳ tìm test mồ côi không liên kết requirement/risk.

## 23. Đánh giá test mồ côi và requirement mồ côi

**Requirement mồ côi** là requirement không có test liên kết. Có thể đây là lỗ hổng thực sự hoặc yêu cầu chưa test được vì phụ thuộc môi trường.

**Test mồ côi** là test không liên kết requirement, risk hoặc mục tiêu kỹ thuật. Có thể test đã lỗi thời, nhưng cũng có thể là test phòng vệ cho lỗi vận hành chưa được ghi thành requirement.

### Cách xử lý

- Với requirement mồ côi: xác định test cần bổ sung, điều kiện không áp dụng hoặc waiver có lý do.
- Với test mồ côi: tìm nguồn gốc, liên kết risk/defect hoặc loại bỏ khi chứng minh không còn giá trị.
- Với code mồ côi: xác minh dead code hoặc vùng chưa được test.
- Với coverage target mồ côi: xác định mục tiêu đã lỗi thời hay test mapping bị thiếu.

Không xóa test chỉ vì không có requirement ID. Trước tiên kiểm tra defect history, security concern và operational behavior mà test có thể đang bảo vệ.

## 24. Tiêu chí hoàn tất bao phủ

“100% coverage” không phải lúc nào cũng là tiêu chí phát hành phù hợp. Nhóm cần định nghĩa exit criteria theo rủi ro và loại coverage.

Ví dụ:

- Tất cả requirement quan trọng có ít nhất một test đã chạy.
- Tất cả lớp tương đương hợp lệ/không hợp lệ quan trọng có đại diện.
- Các biên bắt buộc đã được kiểm tra.
- Mọi rule quan trọng có test riêng hoặc có lý do được phê duyệt.
- Mọi transition hợp lệ quan trọng đã được thực thi.
- Các transition bị cấm có rủi ro cao đã được thử.
- Branch coverage đạt ngưỡng dự án trên phạm vi mã được xác định.
- Không còn nhánh rủi ro cao chưa giải thích.
- Test thất bại có defect hoặc quyết định chấp nhận rủi ro.
- Các mục tiêu đã miễn có lý do, chủ sở hữu và thời hạn xem xét.

Ngưỡng phần trăm phải phù hợp với loại hệ thống, không sao chép máy móc từ dự án khác. Mã tính toán tiền, quyền truy cập hoặc giao dịch có thể cần bằng chứng mạnh hơn một trang hiển thị ít rủi ro.

## 25. Quy trình đối chiếu bao phủ

1. **Chốt phạm vi.** Xác định requirement, luồng nghiệp vụ, module và build.
2. **Tách requirement.** Chia thành acceptance criteria có thể kiểm tra.
3. **Lập partition.** Liệt kê lớp hợp lệ, không hợp lệ và dữ liệu thiếu/sai.
4. **Lập boundary.** Ghi toán tử, đơn vị, điểm ngay dưới/đúng/ngay trên.
5. **Lập decision table.** Liệt kê điều kiện, rule và action.
6. **Lập state model.** Liệt kê trạng thái, sự kiện và chuyển đổi được phép/bị cấm.
7. **Xác định code targets.** Chọn statement, branch, condition, path hoặc data-flow cần đo.
8. **Chọn test case.** Gán dữ liệu và assertion cho từng mục tiêu.
9. **Lập ma trận truy vết.** Nối requirement, coverage target, test, code và risk.
10. **Chạy test và thu bằng chứng.** Ghi build, kết quả, log và coverage report.
11. **Phân tích gap.** Tìm mục tiêu thiếu, test yếu, test trùng và code không được cover.
12. **Đánh giá rủi ro.** Bổ sung test hoặc ghi nhận waiver có lý do.
13. **Cập nhật sau thay đổi.** Thực hiện impact analysis khi requirement hoặc code đổi.
14. **Xác nhận exit criteria.** Báo cáo rõ phần đã cover, chưa test và được miễn.

## 26. Sai lầm thường gặp

- **Dùng một phần trăm coverage duy nhất.** Không cho biết đang đo requirement, dữ liệu hay mã.
- **Đếm test thay vì mục tiêu.** Nhiều test không đồng nghĩa nhiều lớp/rule được bao phủ.
- **Chỉ kiểm tra một giá trị trong mỗi lớp.** Có thể bỏ qua biên hoặc phân lớp sai.
- **Không ghi toán tử biên.** Không biết giá trị đúng ngưỡng được chấp nhận hay từ chối.
- **Nhầm condition coverage với rule coverage.** True/false của điều kiện không chứng minh mọi tổ hợp nghiệp vụ.
- **Nhầm state coverage với transition coverage.** Chạm trạng thái không chứng minh chuyển đổi giữa chúng đúng.
- **Coi branch coverage 100% là đủ.** Không chứng minh assertion, boundary hoặc requirement.
- **Đánh dấu test đã cover chỉ vì code được chạy.** Không kiểm tra expected result.
- **Bỏ qua nhánh không cover mà không giải thích.** Có thể che giấu lỗi hoặc code chết.
- **Dùng pairwise thay cho rule quan trọng.** Tương tác ba điều kiện có thể bị bỏ sót.
- **Không truy vết hai chiều.** Không biết test nào bảo vệ requirement và requirement nào chưa có test.
- **Không cập nhật ma trận sau thay đổi.** Báo cáo coverage trở nên lỗi thời.
- **Xóa test mồ côi ngay.** Có thể bỏ mất kiểm soát cho defect hoặc rủi ro đã biết.
- **Coi test được thiết kế là test đã chạy.** Cần tách Planned, Executed, Passed và Waived.
- **Tối ưu phần trăm thay vì giảm rủi ro.** Có thể tạo test yếu chỉ để đạt ngưỡng.

## 27. Checklist đánh giá bao phủ và truy vết

- Phạm vi requirement và build được xác định.
- Requirement được tách thành acceptance criteria có thể kiểm tra.
- Các lớp tương đương hợp lệ và không hợp lệ được liệt kê.
- Mỗi lớp quan trọng có dữ liệu đại diện.
- Ranh giới có toán tử, đơn vị và expected result rõ.
- Bảng quyết định liệt kê rule và action.
- Điều kiện true/false được kiểm tra ở mức phù hợp.
- State model có trạng thái, sự kiện và transition hợp lệ/bị cấm.
- Transition coverage được phân biệt với state coverage.
- Code coverage criterion được ghi rõ: statement, branch, condition, path hoặc data flow.
- Báo cáo coverage có công cụ, phiên bản, commit và phạm vi source.
- Assertion xác minh hành vi và side effect quan trọng.
- Mỗi coverage target liên kết với test case.
- Mỗi test case liên kết với requirement hoặc risk.
- Test đã thiết kế được phân biệt với test đã chạy và pass.
- Gap, exclusion và waiver có lý do, chủ sở hữu.
- Test mồ côi và requirement mồ côi được rà soát.
- Impact analysis được thực hiện khi requirement hoặc code thay đổi.
- Exit criteria dựa trên rủi ro và loại coverage.

## 28. Kết luận

Đối chiếu bao phủ là quá trình nối các mô hình test với bằng chứng thực thi. Phân lớp tương đương cho biết nhóm đầu vào nào đã được đại diện; giá trị biên kiểm tra nơi quy tắc đổi kết quả; bảng quyết định bao phủ các tổ hợp điều kiện; mô hình trạng thái kiểm tra hành vi theo chuỗi sự kiện; còn coverage cấu trúc cho biết mã nào đã được thực thi. Truy vết nối các mục tiêu đó với yêu cầu, test case, rủi ro và kết quả cụ thể.

Một ma trận tốt không chỉ cho biết phần trăm đã đạt. Nó chỉ ra chính xác test nào bảo vệ quy tắc nào, dữ liệu nào đại diện cho lớp nào, nhánh nào chưa chạy và rủi ro nào vẫn còn. Khi requirement hoặc code thay đổi, nhóm có thể dùng liên kết này để chọn regression test đúng trọng tâm và giải thích mức độ tin cậy của bản phát hành.
