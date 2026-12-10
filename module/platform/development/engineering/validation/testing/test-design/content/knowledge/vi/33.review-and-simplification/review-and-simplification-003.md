# Rà soát phân lớp, biên và tổ hợp chưa được đại diện

## Mục tiêu

Một bộ test có thể chứa nhiều test case nhưng vẫn bỏ sót những vùng hành vi quan trọng. Nguyên nhân thường gặp là các test tập trung vào luồng phổ biến, lấy nhiều dữ liệu trong cùng một lớp tương đương, chỉ kiểm tra một phía của điểm biên hoặc kiểm tra từng điều kiện riêng lẻ mà chưa xét tương tác giữa chúng. Ngược lại, bộ test cũng có thể phình to vì nhiều case lặp lại cùng một hành vi, khác dữ liệu nhưng không làm tăng khả năng phát hiện lỗi.

Rà soát phân lớp, biên và tổ hợp nhằm trả lời ba câu hỏi:

1. **Phân lớp:** mỗi nhóm input có cùng cách xử lý đã có đại diện phù hợp chưa? Các lớp hợp lệ và không hợp lệ có được tách đúng theo quy tắc không?
2. **Biên:** các giá trị ngay trước, tại và ngay sau ngưỡng có được kiểm tra chưa? Biên của từng điều kiện và biên do nhiều điều kiện kết hợp có bị bỏ sót không?
3. **Tổ hợp:** các điều kiện có thể tương tác với nhau đã được đại diện ở mức cần thiết chưa? Có cặp, bộ ba hoặc quy tắc ưu tiên nào chưa có test không?

Rà soát không chỉ đếm số test. Cần đối chiếu test với requirement, mô hình dữ liệu, bảng quyết định, state transition và rủi ro. Một test được tính là đại diện khi nó thực sự đi qua điều kiện đang xét và có assertion đủ nhạy để phát hiện hành vi sai.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này hướng dẫn kiểm kê test hiện có, dựng coverage model, phát hiện lớp tương đương thiếu đại diện, rà giá trị biên, tìm tổ hợp chưa được kiểm tra, chọn kỹ thuật pairwise hoặc combinatorial phù hợp, cân nhắc constraint, ưu tiên theo rủi ro, loại bỏ test dư thừa và duy trì traceability. Ví dụ xuyên suốt sử dụng quy tắc khuyến mãi trong checkout để minh họa cách tìm khoảng trống và đơn giản hóa bộ test.

## 1. Rà soát coverage khác với đếm test

Số lượng test không cho biết bộ test bao phủ hành vi tốt đến đâu. Một bộ có 200 case vẫn có thể bỏ sót giá trị đúng tại ngưỡng, trong khi một bộ nhỏ hơn có thể đại diện tốt cho các lớp và tương tác quan trọng.

### 1.1. Coverage cần gắn với mô hình

Coverage có ý nghĩa phải dựa trên một mô hình có thể kiểm tra, ví dụ:

- Các lớp tương đương của input.
- Các giá trị biên và điểm chuyển đổi.
- Điều kiện và hành động trong decision table.
- Trạng thái và transition hợp lệ/không hợp lệ.
- Các cặp hoặc tổ hợp điều kiện.
- Các rủi ro và requirement cần bảo vệ.

Không nói “đã bao phủ 90%” nếu không nêu rõ 90% của tập nào, cách tính ra sao và test nào cung cấp bằng chứng.

### 1.2. Phân biệt có test với có đại diện

Một lớp tương đương được xem là có đại diện khi:

- Test input thực sự thuộc lớp đó.
- Test đi qua logic xử lý tương ứng.
- Expected result kiểm tra đúng hành vi của lớp.
- Assertion có thể phát hiện một sai lệch đáng kể.
- Test không bị bỏ qua hoặc vô tình chạy vào nhánh khác.

Ví dụ, test giá trị 100 và 101 không chứng minh lớp “giá trị lớn hơn 100” được bao phủ nếu cả hai đều bị chuẩn hóa về 100 trước khi vào logic cần kiểm tra.

### 1.3. Phân biệt khoảng trống và lỗi test

Một requirement có thể chưa được kiểm tra vì:

- Chưa có test case.
- Có test nhưng dữ liệu không kích hoạt điều kiện.
- Có test nhưng assertion quá yếu.
- Test bị skip hoặc không nằm trong pipeline.
- Test chỉ dùng mock khiến logic cần kiểm tra không chạy.
- Test có nhưng kết quả không truy vết được tới requirement.

Chỉ thêm case mới khi xác định được khoảng trống thực sự. Nếu test hiện có không đại diện vì setup hoặc assertion sai, cần sửa test đó.

## 2. Chuẩn bị đầu vào cho buổi review

Rà soát tốt bắt đầu bằng việc thu thập đúng tài liệu và bằng chứng. Không nên suy ra lớp, biên hoặc tổ hợp chỉ từ tên test.

### 2.1. Nguồn cần đối chiếu

- Requirement và acceptance criteria hiện hành.
- Business rule hoặc policy.
- Schema, data contract và validation rule.
- Decision table hoặc state model nếu có.
- Danh sách test case và dữ liệu test.
- Kết quả chạy gần nhất, trạng thái skip và flaky.
- Risk register, incident hoặc defect lịch sử.
- Những giới hạn kỹ thuật làm một số tổ hợp không thể xảy ra.

### 2.2. Xác nhận phiên bản nguồn

Ghi version hoặc revision của requirement, rule và test suite. Nếu requirement thay đổi nhưng test chưa cập nhật, review có thể đánh giá sai coverage.

### 2.3. Chuẩn hóa thuật ngữ

Dùng cùng một tên cho điều kiện ở requirement, decision table và test case. Ví dụ, “khách hàng VIP”, “hạng Gold” và “premium member” không nên bị coi là ba lớp khác nhau nếu chúng cùng mô tả một giá trị nghiệp vụ.

### 2.4. Ghi nhận giả định và câu hỏi mở

Nếu quy tắc không xác định rõ giá trị biên có bao gồm hay không, ghi thành câu hỏi cần product owner hoặc người sở hữu rule xác nhận. Không tự chọn cách diễn giải rồi tính coverage như thể đó là contract.

## 3. Dựng bản đồ phân lớp tương đương

Phân lớp tương đương nhóm các input được kỳ vọng xử lý giống nhau. Review cần kiểm tra cả cách chia lớp lẫn test đại diện cho mỗi lớp.

### 3.1. Tách lớp hợp lệ và không hợp lệ

Với mỗi input, lập danh sách:

- Lớp hợp lệ: dữ liệu được chấp nhận và có thể tiếp tục xử lý.
- Lớp không hợp lệ: dữ liệu bị từ chối theo rule.
- Lớp đặc biệt: giá trị có semantics riêng, ví dụ null, empty, default, unknown hoặc legacy.

Không gom mọi input bị từ chối thành một lớp nếu chúng tạo error code, state hoặc side effect khác nhau.

### 3.2. Ví dụ lớp tương đương cho số lượng

Giả sử checkout yêu cầu số lượng nguyên từ 1 đến 20:

| Lớp | Miền giá trị | Hợp lệ? | Đại diện gợi ý |
|---|---|---|---|
| EQ-01 | Nhỏ hơn 1 | Không | 0 hoặc -1 |
| EQ-02 | Từ 1 đến 20 | Có | 5 |
| EQ-03 | Lớn hơn 20 | Không | 21 |
| EQ-04 | Không phải số nguyên | Không | 2.5 |
| EQ-05 | Null hoặc thiếu | Theo contract | null hoặc field omitted |
| EQ-06 | Dạng chuỗi không parse được | Không | "many" |

Đại diện trong bảng chỉ là ví dụ. Nếu null và field omitted có semantics khác nhau, chúng phải là hai lớp riêng.

### 3.3. Không chia lớp theo giá trị tùy tiện

Hai giá trị thuộc cùng một lớp khi cùng đi qua quy tắc và có cùng loại expected behavior. Không chia thành nhiều lớp chỉ vì chúng khác nhau về số học nếu hệ thống xử lý giống nhau.

Ngược lại, không gộp các giá trị nếu:

- Một giá trị kích hoạt nhánh riêng.
- Một giá trị tạo side effect khác.
- Một giá trị được chuẩn hóa khác.
- Một giá trị có error code riêng.
- Một giá trị đi qua quyền hoặc policy khác.

### 3.4. Rà soát đại diện theo lớp

Với từng lớp, ghi:

- Test ID đại diện.
- Input cụ thể.
- Điều kiện để chắc chắn input thuộc lớp.
- Expected result.
- Assertion xác nhận điều gì.
- Trạng thái chạy gần nhất.

Nếu không tìm được test ID, đánh dấu lớp chưa được đại diện. Nếu có test ID nhưng không chứng minh được nhánh, đánh dấu cần xác minh.

### 3.5. Một test có thể đại diện nhiều lớp không?

Có thể, nhưng chỉ khi từng lớp thực sự được kích hoạt và được quan sát. Một test parameterized có nhiều dataset có thể đại diện nhiều lớp. Một test đơn chỉ gửi một input không thể tự động đại diện nhiều lớp chỉ vì assertion của nó tổng quát.

### 3.6. Lớp con và partition refinement

Trong lúc review, một lớp lớn có thể cần tách nhỏ khi phát hiện quy tắc mới. Ví dụ, “coupon không hợp lệ” có thể gồm:

- Coupon không tồn tại.
- Coupon đã hết hạn.
- Coupon chưa đến thời điểm hiệu lực.
- Coupon đã sử dụng hết lượt.
- Coupon không áp dụng cho sản phẩm hiện tại.

Nếu các trường hợp này có error code hoặc hành vi khác nhau, giữ chúng thành các lớp riêng. Sau khi tách lớp, cập nhật coverage model và kiểm tra lại test đại diện.

## 4. Rà soát giá trị biên

Lỗi thường tập trung ở điểm chuyển từ một hành vi sang hành vi khác. Review cần kiểm tra cả ngưỡng đơn và ngưỡng phát sinh từ nhiều điều kiện.

### 4.1. Ba điểm cơ bản quanh một ngưỡng

Với ngưỡng T, kiểm tra:

- T - 1 đơn vị hợp lệ của miền dữ liệu.
- T.
- T + 1 đơn vị hợp lệ của miền dữ liệu.

Đơn vị phụ thuộc kiểu dữ liệu. Với số nguyên có thể là 1; với tiền tệ có thể là 0,01; với timestamp có thể là một tick hoặc một giây theo precision của contract.

### 4.2. Ví dụ ngưỡng khuyến mãi

Giả sử coupon giảm 10% khi subtotal đạt ít nhất 500.000 đồng:

| Test | Subtotal | Expected |
|---|---:|---|
| BND-01 | 499.999 | Không áp dụng coupon |
| BND-02 | 500.000 | Áp dụng giảm 10% |
| BND-03 | 500.001 | Áp dụng giảm 10% |

Ba test này kiểm tra ngưỡng bao gồm giá trị 500.000. Nếu rule là lớn hơn 500.000, expected tại đúng ngưỡng phải thay đổi.

### 4.3. Kiểm tra cả hai phía của biên

Chỉ test tại T chưa đủ. Một lỗi so sánh > thay vì >= có thể được phát hiện bằng T, nhưng lỗi sai ở phía dưới hoặc phía trên có thể cần hai test lân cận. Rà cả ba điểm giúp phát hiện:

- Ngưỡng bị dịch một đơn vị.
- Toán tử so sánh sai.
- Làm tròn trước khi so sánh.
- Chuyển đổi đơn vị sai.
- Điều kiện bị đảo.

### 4.4. Biên của miền dữ liệu

Ngoài business threshold, rà:

- Min/max được hỗ trợ.
- Zero và số âm.
- Empty và null.
- Độ dài chuỗi nhỏ nhất/lớn nhất.
- Kích thước payload.
- Ngày đầu/cuối kỳ.
- Timestamp ngay trước/tại/sau expiry.
- Giá trị lớn nhất của kiểu dữ liệu hoặc giới hạn lưu trữ.

Không phải mọi miền đều có T - 1 hoặc T + 1 theo nghĩa số học. Với ngày tháng, timezone và precision, cần chọn giá trị lân cận theo semantics thực tế.

### 4.5. Biên mở và biên đóng

Phân biệt:

- Khoảng đóng: min <= x <= max.
- Khoảng mở: min < x < max.
- Nửa mở: min <= x < max hoặc min < x <= max.

Test cần chứng minh toán tử ở cả hai đầu. Nếu rule dùng khoảng thời gian, xác định timezone, inclusive/exclusive và độ chính xác timestamp.

### 4.6. Biên sau chuẩn hóa

Nếu hệ thống làm tròn, trim, normalize hoặc đổi đơn vị trước khi kiểm tra, cần xác định biên ở giai đoạn nào:

1. Giá trị raw nhận từ caller.
2. Giá trị đã parse.
3. Giá trị đã normalize.
4. Giá trị dùng trong business rule.

Ví dụ 499.999 đồng có thể được làm tròn thành 500.000 trước khi kiểm tra coupon. Test phải theo contract quy định thứ tự này.

## 5. Rà soát biên theo thời gian và ngày tháng

Thời gian có nhiều điểm biên dễ bị bỏ sót vì phụ thuộc timezone, precision và lịch.

### 5.1. Expiration và validity window

Với coupon hết hạn tại thời điểm E, xác định rule:

- Có hiệu lực khi now < E?
- Có hiệu lực khi now <= E?
- Hết hạn từ đầu ngày E hay đúng timestamp E?

Kiểm tra ngay trước E, đúng E và ngay sau E. Dùng clock có thể điều khiển để test tái lập.

### 5.2. Timezone và daylight saving

Nếu rule dùng local date, test cần xác định timezone của business. Nếu dùng UTC timestamp, không so sánh trực tiếp với local time chưa chuyển đổi.

Rà các thời điểm đổi ngày, cuối tháng, năm nhuận và chuyển đổi daylight saving nếu timezone áp dụng có quy tắc đó.

### 5.3. Ngày cuối tháng và năm nhuận

Ví dụ subscription gia hạn vào ngày 31:

- Tháng có 31 ngày.
- Tháng có 30 ngày.
- Tháng 2 năm thường.
- Tháng 2 năm nhuận.

Expected date cần theo contract: chuyển sang ngày cuối tháng, sang ngày 1 tháng kế tiếp hay giữ quy tắc khác.

### 5.4. Khoảng thời gian chồng lấn

Nếu hai khoảng thời gian có thể giao nhau, test các trường hợp:

- Kết thúc đúng lúc khoảng khác bắt đầu.
- Chồng lấn một đơn vị thời gian nhỏ nhất.
- Một khoảng bao trùm khoảng còn lại.
- Hai khoảng bằng nhau.
- Hai khoảng rời nhau nhưng sát biên.

Đây là các biên quan hệ, không chỉ biên của một giá trị đơn.

## 6. Rà soát tổ hợp điều kiện

Một rule thường phụ thuộc nhiều điều kiện. Test từng điều kiện riêng không chứng minh hệ thống xử lý đúng khi chúng xuất hiện cùng nhau.

### 6.1. Xác định factors và values

Factor là một điều kiện đầu vào hoặc trạng thái có thể thay đổi. Value là các giá trị hoặc lớp của factor đó.

Ví dụ checkout có:

- Hạng thành viên: Standard, Gold.
- Subtotal: dưới ngưỡng, đạt ngưỡng.
- Coupon: không có, hợp lệ, không hợp lệ.
- Khu vực giao hàng: nội thành, ngoại thành.

Tích Descartes của các factor có thể tạo rất nhiều tổ hợp. Nếu có 2 x 2 x 3 x 2 values, có 24 tổ hợp thô.

### 6.2. Không phải mọi tổ hợp đều hợp lệ

Một số combination có thể không thể xảy ra hoặc bị chặn bởi validation trước đó. Ví dụ coupon loại Gold-only không thể hợp lệ với thành viên Standard. Ghi constraint rõ ràng để không tính các combination bất khả thi như coverage bị thiếu.

### 6.3. Tổ hợp có thể thay đổi expected result

Ví dụ coupon hợp lệ nhưng chỉ áp dụng cho Gold. Nếu test riêng:

- Gold với coupon hợp lệ.
- Standard không có coupon.

thì chưa kiểm tra được Standard gửi coupon Gold-only bị từ chối.

Test cần đại diện tương tác giữa member tier và coupon eligibility.

### 6.4. Tương tác hai chiều và nhiều chiều

- **Pairwise:** mọi cặp giá trị giữa hai factor đều xuất hiện ít nhất một lần.
- **3-way:** mọi bộ ba giá trị giữa ba factor đều xuất hiện.
- **N-way:** bao phủ tổ hợp theo số chiều đã chọn.
- **Exhaustive:** kiểm tra mọi combination hợp lệ.

Pairwise thường giảm đáng kể số case, nhưng không đảm bảo phát hiện defect chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng kết hợp.

### 6.5. Chọn mức tương tác theo rủi ro

Dùng pairwise cho các factor có tương tác phổ biến và rủi ro vừa phải. Tăng lên 3-way hoặc exhaustive cho:

- Quy tắc thanh toán và tiền.
- Authorization kết hợp tenant/resource/action.
- State transition có side effect.
- Điều kiện ưu tiên hoặc override.
- Rule có lịch sử defect do tương tác nhiều chiều.
- Tổ hợp có thể gây mất dữ liệu hoặc vi phạm compliance.

## 7. Dùng decision table để phát hiện tổ hợp thiếu

Decision table biểu diễn điều kiện và hành động. Nó hữu ích khi expected result phụ thuộc tổ hợp điều kiện hoặc thứ tự ưu tiên.

### 7.1. Ví dụ rule khuyến mãi

Giả sử:

- Coupon hợp lệ mới có thể áp dụng.
- Coupon Gold-only yêu cầu thành viên Gold.
- Subtotal phải đạt 500.000 đồng.
- Gold được giảm thêm 5% nếu coupon đã được chấp nhận.

Một bảng rút gọn:

| Điều kiện/hành động | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Coupon hợp lệ | Có | Có | Có | Không | Có |
| Coupon Gold-only | Không | Có | Có | Không | Có |
| Member Gold | Không | Không | Có | Có | Có |
| Subtotal đạt ngưỡng | Có | Có | Có | Có | Không |
| Áp dụng coupon | Có | Không | Có | Không | Không |
| Áp dụng Gold bonus | Không | Không | Có | Không | Không |

R2 kiểm tra coupon Gold-only với Standard. R3 kiểm tra tương tác Gold, coupon và ngưỡng. R5 kiểm tra biên nghiệp vụ subtotal chưa đạt.

Bảng thực tế cần bao gồm mọi rule và action, không chỉ các cột minh họa.

### 7.2. Mỗi rule cần test đại diện

Nếu hai cột có cùng điều kiện và hành động, có thể chúng là duplicate rule hoặc còn thiếu một condition. Nếu một cột chưa có test, đó là khoảng trống. Nếu cột không thể xảy ra, ghi constraint và lý do.

### 7.3. Kiểm tra điều kiện ưu tiên

Khi nhiều rule cùng đúng, cần biết:

- Rule nào có ưu tiên cao hơn?
- Có cộng dồn discount không?
- Có chọn mức giảm lớn nhất không?
- Có loại trừ nhau không?
- Có giới hạn discount tối đa không?

Test mỗi rule riêng lẻ chưa chứng minh arbitration khi nhiều rule cùng đủ điều kiện.

### 7.4. Bảng quyết định và test traceability

Gán ID cho từng rule, ví dụ PROMO-R1. Gắn ID rule vào test case và ghi điều kiện cụ thể mà test kích hoạt. Điều này giúp review nhanh xem rule nào chưa có đại diện.

## 8. Pairwise testing: cách dùng và giới hạn

Pairwise testing tạo tập test sao cho mọi cặp giá trị của hai factor đều xuất hiện ít nhất một lần, trong phạm vi constraint đã khai báo.

### 8.1. Khi nào pairwise hữu ích?

- Có nhiều factor và mỗi factor có vài giá trị.
- Phần lớn defect dự kiến đến từ tương tác hai chiều.
- Exhaustive testing quá tốn kém.
- Có thể xác định constraint hợp lệ.

### 8.2. Ví dụ factor

| Factor | Values |
|---|---|
| Member | Standard, Gold |
| Coupon | None, Valid, Invalid |
| Subtotal | Below, AtOrAbove |
| Region | Local, Remote |

Có 24 combination thô. Pairwise suite có thể nhỏ hơn đáng kể, nhưng số case chính xác phụ thuộc thuật toán và constraint.

### 8.3. Pairwise không thay thế biên

Nếu Subtotal chỉ có hai value Below và AtOrAbove, pairwise không tự bảo đảm test các giá trị 499.999, 500.000 và 500.001. Boundary value cần được đưa vào value set trước khi sinh tổ hợp hoặc được kiểm tra riêng.

### 8.4. Pairwise không bảo đảm rule coverage

Một cặp có thể xuất hiện nhưng test không assert action đúng. Coverage của combination cần đi kèm expected result. Đừng đánh dấu covered chỉ vì dữ liệu xuất hiện trong một test.

### 8.5. Xác nhận output của công cụ sinh pairwise

Khi dùng tool:

- Kiểm tra tất cả factor/value đã được nhập.
- Kiểm tra constraint.
- Kiểm tra mọi cặp hợp lệ có mặt.
- Kiểm tra expected result của từng case.
- Lưu seed, version và cấu hình tool.
- Thêm test thủ công cho rủi ro cao hoặc rule nhiều chiều.

Tool sinh tổ hợp không biết business rule nếu người thiết kế không mô hình hóa chúng.

## 9. Constraint và tổ hợp không thể xảy ra

Constraint giảm số tổ hợp nhưng có thể gây thiếu coverage nếu viết sai.

### 9.1. Phân biệt impossible và invalid

- **Impossible combination:** hệ thống không thể tạo ra trạng thái đó theo model, ví dụ một subscription chưa được tạo nhưng đã có renewal event trong cùng aggregate.
- **Invalid input combination:** caller có thể gửi tổ hợp đó nhưng hệ thống phải từ chối.

Không loại invalid input khỏi test chỉ vì nó không hợp lệ. Đó chính là hành vi cần kiểm tra.

### 9.2. Ghi constraint có lý do

Mỗi constraint cần có:

- Biểu thức điều kiện.
- Nguồn requirement hoặc model.
- Lý do combination không thể xảy ra.
- Cách xác minh constraint vẫn đúng.

Không dùng constraint để giảm số case cho tiện nếu chưa có bằng chứng nghiệp vụ.

### 9.3. Constraint phụ thuộc state

Một tổ hợp có thể không hợp lệ ở state hiện tại nhưng hợp lệ ở state khác. Ví dụ thao tác refund chỉ hợp lệ sau capture. Cần mô hình hóa state như factor hoặc thiết kế transition test riêng.

### 9.4. Kiểm tra constraint quá rộng

Nếu constraint vô tình loại toàn bộ các case có member Standard và coupon Gold-only, test sẽ không bao giờ kiểm tra hệ thống từ chối tổ hợp sai. Đây là lỗi mô hình hóa nghiêm trọng.

## 10. Tìm khoảng trống giữa phân lớp, biên và tổ hợp

Ba kỹ thuật bổ sung cho nhau. Rà soát cần kiểm tra các giao điểm, không chỉ từng danh sách độc lập.

### 10.1. Biên nằm trong lớp nào?

Giá trị tại ngưỡng có thể thuộc lớp hợp lệ hoặc không hợp lệ tùy toán tử. Nếu test suite có đại diện cho hai lớp nhưng không test đúng giá trị chuyển lớp, boundary vẫn thiếu.

### 10.2. Biên có tương tác với factor khác không?

Ví dụ subtotal vừa đạt ngưỡng, coupon vừa hết hạn và member thuộc Gold. Mỗi yếu tố riêng lẻ có test, nhưng combination có thể làm lộ thứ tự kiểm tra sai:

- Coupon expiry được kiểm tra trước eligibility?
- Member bonus được áp dụng trước hay sau coupon?
- Threshold tính trên subtotal trước hay sau discount?

### 10.3. Tạo coverage map

Với mỗi requirement, lập các cột:

- Partition ID.
- Boundary ID.
- Decision rule ID.
- Factor/pair ID.
- Risk ID.
- Test ID.
- Assertion/evidence.

Đánh dấu trạng thái Covered, Partial, Missing, Invalid hoặc N/A. Mọi N/A cần có lý do.

### 10.4. Phân biệt partial coverage

Một test có thể đi qua điều kiện nhưng không kiểm tra action. Ví dụ test tạo đơn với coupon nhưng chỉ assert response 201, không kiểm tra discount. Khi đó partition có thể được kích hoạt, nhưng rule về giá chưa được xác minh.

### 10.5. Kiểm tra thứ tự xử lý

Nếu nhiều điều kiện cùng sai, hệ thống có thể trả lỗi đầu tiên theo thứ tự validation. Test cần xác định contract có quy định lỗi ưu tiên hay không. Nếu có, test tổ hợp để xác minh thứ tự. Nếu không, đừng assert một lỗi cụ thể khi nhiều lỗi đều hợp lệ.

## 11. Đánh giá test dư thừa và khả năng loại bỏ

Rà soát không chỉ tìm thiếu. Test trùng lặp làm suite chậm, khó đọc và tăng chi phí bảo trì.

### 11.1. Khi nào hai test có thể trùng?

Hai test có thể dư thừa nếu:

- Cùng lớp tương đương.
- Cùng nhánh rule và cùng expected behavior.
- Cùng boundary đã được đại diện tốt hơn.
- Cùng assertion và không bổ sung rủi ro mới.
- Chỉ khác ID hoặc dữ liệu không ảnh hưởng đến hành vi.

Khác input không có nghĩa khác coverage.

### 11.2. Không loại test chỉ vì cùng kết quả

Hai test cùng trả 400 có thể bảo vệ hai lớp lỗi khác nhau. Ví dụ coupon hết hạn và coupon không tồn tại có thể cần error code, audit hoặc telemetry khác nhau.

Giữ riêng khi khác requirement, risk, state, side effect hoặc error contract.

### 11.3. Subsumption

Test A subsume test B nếu A kiểm tra được toàn bộ điều mà B định bảo vệ trong cùng điều kiện và có assertion ít nhất tương đương. Chỉ loại B khi có bằng chứng subsumption, không dựa vào cảm giác.

### 11.4. Giảm test nhưng giữ dữ liệu

Có thể hợp nhất nhiều case cùng lớp thành parameterized test. Mỗi dataset vẫn cần ID, expected result và traceability riêng. Không gộp theo cách làm mất khả năng xác định dataset nào fail.

### 11.5. Cân nhắc chi phí và độ tin cậy

Một test chạy lâu nhưng bảo vệ rủi ro cao có thể đáng giữ. Một test nhanh nhưng flaky và không có assertion có giá trị thấp cần sửa hoặc loại. Review nên xét cả signal quality, runtime, flakiness và maintenance cost.

## 12. Ưu tiên khoảng trống theo rủi ro

Không phải mọi khoảng trống đều cần bổ sung ngay. Ưu tiên dựa trên tác động nếu lỗi xảy ra, khả năng xảy ra và khả năng phát hiện.

### 12.1. Các yếu tố đánh giá

- Mức độ thiệt hại nghiệp vụ.
- Số người dùng hoặc giao dịch bị ảnh hưởng.
- Khả năng xảy ra do độ phức tạp hoặc lịch sử defect.
- Khả năng phát hiện bằng production monitoring.
- Khả năng phục hồi hoặc rollback.
- Tính nhạy cảm về tiền, dữ liệu, quyền và compliance.

### 12.2. Ma trận ưu tiên

| Khoảng trống | Tác động | Khả năng xảy ra | Ưu tiên gợi ý |
|---|---|---|---|
| Coupon áp dụng sai gây giảm tiền | Cao | Trung bình | Cao |
| Biên hiển thị tooltip lệch 1 px | Thấp | Thấp | Thấp |
| Hai request đồng thời dùng cùng mã ưu đãi | Cao | Trung bình | Cao |
| Màu trạng thái hiếm gặp sai nhẹ | Thấp | Trung bình | Thấp |
| User khác tenant truy cập đơn | Rất cao | Thấp đến trung bình | Cao |

### 12.3. Rủi ro có thể nâng mức coverage

Một cặp điều kiện thường chỉ cần pairwise, nhưng nếu cặp đó liên quan đến authorization và tenant isolation, cần test rõ từng tổ hợp và state. Rủi ro có thể yêu cầu kiểm tra 3-way hoặc exhaustive ở một miền nhỏ.

### 12.4. Dùng defect history

Lỗi đã từng xảy ra là bằng chứng tốt để ưu tiên. Nếu defect cũ liên quan đến coupon expiry đúng nửa đêm, test regression phải giữ timestamp ngay tại biên và timezone thực tế.

## 13. Ví dụ xuyên suốt: rà soát test cho coupon checkout

Giả sử hệ thống có rule:

- Coupon có thể không tồn tại, hợp lệ hoặc hết hạn.
- Một số coupon chỉ dành cho Gold.
- Subtotal phải đạt 500.000 đồng mới được giảm.
- Gold có thêm ưu đãi 5%.
- Tổng giảm không vượt 30% subtotal.
- Không được tạo discount âm hoặc tổng thanh toán âm.

Các rule này là giả định minh họa; dự án thực tế phải dùng policy đã được xác nhận.

### 13.1. Bản đồ partition

| Factor | Partition | Giá trị đại diện |
|---|---|---|
| Coupon status | Không có | None |
| Coupon status | Hợp lệ | Valid |
| Coupon status | Hết hạn | Expired |
| Coupon status | Không tồn tại | Unknown |
| Coupon scope | Dùng chung | General |
| Coupon scope | Gold-only | GoldOnly |
| Member tier | Standard | Standard |
| Member tier | Gold | Gold |
| Subtotal | Dưới ngưỡng | 499.999 |
| Subtotal | Đúng ngưỡng | 500.000 |
| Subtotal | Trên ngưỡng | 500.001 |

### 13.2. Rà biên subtotal

| ID | Subtotal | Coupon hợp lệ | Expected |
|---|---:|---|---|
| CPN-B01 | 499.999 | Có | Không giảm theo threshold |
| CPN-B02 | 500.000 | Có | Được xét áp dụng coupon |
| CPN-B03 | 500.001 | Có | Được xét áp dụng coupon |

Nếu threshold được tính trên subtotal sau discount, cần thêm test xác định thứ tự tính. Nếu tính trước discount, ghi rõ trong expected result.

### 13.3. Rà tương tác member và coupon scope

| ID | Member | Coupon scope | Expected |
|---|---|---|---|
| CPN-I01 | Standard | General | Coupon có thể áp dụng nếu các điều kiện khác đạt |
| CPN-I02 | Gold | General | Coupon và Gold bonus theo rule |
| CPN-I03 | Standard | GoldOnly | Từ chối coupon Gold-only |
| CPN-I04 | Gold | GoldOnly | Coupon đủ điều kiện nếu còn hiệu lực |

Nếu suite chỉ có I01 và I04, nó chưa kiểm tra rõ trường hợp Standard dùng coupon Gold-only.

### 13.4. Rà tương tác expiry và threshold

Một coupon hết hạn không nên được chấp nhận chỉ vì subtotal đạt ngưỡng. Test kết hợp:

- Subtotal dưới ngưỡng và coupon hết hạn.
- Subtotal đúng ngưỡng và coupon hết hạn.
- Subtotal trên ngưỡng và coupon hết hạn.

Nếu expected result giống nhau và không có side effect khác, có thể chọn đại diện theo risk thay vì giữ mọi combination. Nhưng phải kiểm tra rằng threshold không vô tình làm thay đổi cách xử lý expiry.

### 13.5. Rà discount cap

Nếu coupon discount cộng với Gold bonus vượt 30%, cần test:

- Tổng discount thấp hơn cap.
- Tổng discount đúng cap.
- Tổng discount vượt cap một đơn vị nhỏ nhất.
- Giá trị đầu vào khiến discount có thể âm hoặc tổng tiền bằng/nhỏ hơn zero.

Đây là biên tính toán và tương tác nhiều rule. Test riêng coupon và Gold bonus không đủ để chứng minh cap được áp dụng đúng.

### 13.6. Khoảng trống ưu tiên cao

Các case nên ưu tiên nếu chưa có:

- Standard dùng coupon Gold-only.
- Coupon hết hạn tại đúng thời điểm hết hạn.
- Subtotal đúng 500.000.
- Coupon cộng Gold bonus chạm và vượt cap 30%.
- Hai checkout đồng thời cùng dùng một coupon giới hạn lượt.
- Retry cùng idempotency key không áp dụng discount hai lần.

## 14. Phát hiện test thiếu nhạy bằng mutation hoặc fault thinking

Một test có thể chạy qua lớp và biên nhưng assertion không phát hiện được lỗi. Hãy thử nghĩ một thay đổi nhỏ có thể làm sai rule.

### 14.1. Mutant tư duy

Ví dụ:

- Đổi >= thành > ở threshold.
- Đổi Gold-only thành General.
- Bỏ kiểm tra coupon expiry.
- Đổi cap 30% thành 35%.
- Bỏ điều kiện tenant.
- Làm tròn trước thay vì sau khi tính discount.

Hỏi: test hiện tại nào sẽ fail nếu thay đổi đó xuất hiện?

### 14.2. Không cần chạy mutation tool cho mọi review

Fault thinking có thể dùng trong review thủ công. Mutation testing tự động phù hợp khi rule quan trọng và code/tool hỗ trợ. Không biến mỗi mutation thành một test mới nếu một test hiện có đã giết được mutant.

### 14.3. Assertion cần kiểm tra đúng outcome

Nếu test chỉ assert status 200, mutant làm sai total có thể vẫn pass. Bổ sung assertion về amount, discount breakdown hoặc invariant liên quan.

### 14.4. Phân biệt mutant tương đương

Một thay đổi code không làm thay đổi hành vi có thể tạo mutant tương đương. Không coi test suite yếu chỉ vì không phát hiện mutant không thể quan sát qua contract đang kiểm tra.

## 15. Quy trình review theo từng lớp

Thực hiện review tuần tự giúp tránh bỏ sót và giữ được lý do của từng quyết định.

### 15.1. Bước 1: xác định requirement và rule

Chọn một nhóm hành vi có phạm vi rõ. Ghi ID, version, actor, điều kiện và expected outcome.

### 15.2. Bước 2: liệt kê partition

Tách lớp hợp lệ, không hợp lệ và đặc biệt. Xác định lớp nào có semantics khác nhau.

### 15.3. Bước 3: map test hiện có

Với mỗi lớp, tìm test ID, input, setup và assertion. Không tính test chỉ dựa trên tên.

### 15.4. Bước 4: rà biên

Liệt kê min/max, threshold, expiry, length, size và các điểm chuyển đổi. Kiểm tra trước/tại/sau mỗi biên có ý nghĩa.

### 15.5. Bước 5: lập decision table

Liệt kê condition, action, rule và priority. Tìm rule không có test hoặc test chỉ kiểm tra condition mà chưa kiểm tra action.

### 15.6. Bước 6: lập factor model

Chọn các factor có thể tương tác. Ghi values và constraint với nguồn giải thích.

### 15.7. Bước 7: chọn interaction strength

Chọn pairwise, 3-way hoặc exhaustive theo rủi ro. Không dùng pairwise như một cam kết bao phủ mọi lỗi nhiều chiều.

### 15.8. Bước 8: đánh giá test dư thừa

Kiểm tra lớp, rule, boundary và assertion của từng test. Gộp parameterized data khi phù hợp, giữ lại case có risk hoặc expected behavior khác.

### 15.9. Bước 9: ưu tiên khoảng trống

Xếp theo impact, likelihood, detectability và lịch sử defect. Bổ sung test cho rủi ro cao trước.

### 15.10. Bước 10: xác nhận và truy vết

Chạy test, lưu kết quả, gắn requirement/rule/risk ID và cập nhật coverage map. Mọi Missing, Partial và N/A cần có lý do hoặc hành động tiếp theo.

## 16. Mẫu coverage map

Dùng một bảng thống nhất để reviewer nhìn thấy mối liên hệ giữa mô hình và test.

| Requirement | Partition | Boundary | Rule/Combination | Test ID | Assertion | Coverage |
|---|---|---|---|---|---|---|
| REQ-PRICE-01 | Subtotal below | 499.999 | Coupon threshold | CPN-B01 | Không discount | Covered |
| REQ-PRICE-01 | At threshold | 500.000 | Coupon threshold | CPN-B02 | Discount được xét | Covered |
| REQ-COUPON-02 | Standard | — | Gold-only coupon | — | — | Missing |
| REQ-COUPON-02 | Gold | — | Gold-only coupon | CPN-I04 | Coupon hợp lệ | Covered |
| REQ-PRICE-03 | Gold + coupon | Cap boundary | Discount cap | — | Final discount <= 30% | Missing |

Trạng thái có thể dùng:

- **Covered:** có test đang chạy và assertion đủ chứng minh.
- **Partial:** test kích hoạt điều kiện nhưng thiếu assertion hoặc chỉ kiểm tra một phần rule.
- **Missing:** chưa có test đại diện.
- **Invalid:** test tồn tại nhưng setup, execution hoặc assertion không hợp lệ.
- **N/A:** combination không thể xảy ra hoặc ngoài scope, có lý do.

## 17. Mẫu ghi nhận khoảng trống và đề xuất test

~~~text
Gap ID:
Requirement / Rule ID:
Risk:

Missing partition / boundary / combination:
Current representative tests:
Why current tests are insufficient:
Constraint or assumption:

Proposed input and precondition:
Entry point:
Expected result:
Primary assertion:
Secondary side-effect assertions:

Priority:
Owner:
Evidence after implementation:
Status:
~~~

Mẫu này giúp phân biệt một khoảng trống có căn cứ với đề xuất test chỉ dựa trên trực giác.

## 18. Review traceability và chất lượng assertion

Một dòng coverage map không đủ nếu không chứng minh được đường đi và kết quả.

### 18.1. Truy vết hai chiều

- Requirement/rule dẫn tới test case nào?
- Test case bảo vệ requirement/rule nào?
- Nếu test bị xóa, coverage nào mất?
- Nếu requirement đổi, test nào cần review?

### 18.2. Kiểm tra test đang được thực thi

Xác nhận test:

- Được phát hiện bởi test runner.
- Không bị skip do tag hoặc environment.
- Không bị quarantine mà không có kế hoạch.
- Chạy trên pipeline phù hợp.
- Có kết quả và log có thể truy xuất.

Test nằm trong repository nhưng không được thực thi không nên được tính là coverage vận hành đầy đủ.

### 18.3. Kiểm tra assertion

Assertion cần kiểm tra giá trị, state hoặc side effect liên quan đến rule. Nếu test chỉ assert không exception hoặc status thành công, có thể chưa đủ.

### 18.4. Kiểm tra dữ liệu test

Đảm bảo dữ liệu không bị fixture default, factory hoặc normalization thay đổi trước khi đến logic mục tiêu. Ghi input thực tế tại boundary khi cần xác minh.

### 18.5. Kiểm tra test double

Nếu mock thay thế component chứa rule đang được rà soát, test không chứng minh rule đó. Chọn test level khác hoặc dùng implementation thật của component cần xác minh.

## 19. Anti-pattern trong review coverage

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Đếm test thay cho mô hình coverage | Nhiều test nhưng vẫn thiếu rule | Map theo partition, boundary và combination |
| Đánh dấu covered theo tên test | Test có thể không kích hoạt điều kiện | Kiểm tra input, setup và assertion |
| Gộp mọi input invalid thành một lớp | Bỏ sót error behavior khác nhau | Tách theo semantics và side effect |
| Chỉ test giá trị tại ngưỡng | Bỏ sót lỗi lệch một đơn vị | Test trước/tại/sau biên |
| Chỉ kiểm tra từng factor riêng | Bỏ sót interaction defect | Decision table và pairwise/3-way |
| Dùng pairwise cho mọi rủi ro | Bỏ sót lỗi 3-way trở lên | Tăng strength theo risk |
| Loại tổ hợp invalid khỏi suite | Không kiểm tra hệ thống từ chối input sai | Phân biệt impossible và invalid |
| Constraint không có nguồn | Loại nhầm combination quan trọng | Ghi rule và lý do |
| Giữ mọi test khác dữ liệu | Suite lớn nhưng signal thấp | Đánh giá lớp, rule và assertion |
| Xóa test cùng expected result | Có thể mất coverage của rule khác | Kiểm tra subsumption và traceability |
| Chỉ assert status code | Bỏ sót sai giá trị hoặc side effect | Assert outcome nghiệp vụ |
| Tính test bị skip là covered | Không có bằng chứng thực thi | Báo execution coverage riêng |
| Sửa test để khớp implementation | Hợp thức hóa bug | Đối chiếu requirement trước |

## 20. Checklist cho buổi review

- [ ] Requirement và business rule có version/owner rõ.
- [ ] Các input được chia thành lớp hợp lệ, không hợp lệ và đặc biệt.
- [ ] Mỗi lớp có test đại diện hoặc lý do N/A.
- [ ] Input thực tế được xác nhận thuộc đúng lớp.
- [ ] Test assertion kiểm tra expected behavior của lớp.
- [ ] Lớp lớn được tách khi có semantics hoặc error behavior khác nhau.
- [ ] Min/max, threshold và expiry được xác định.
- [ ] Có test ngay trước, tại và ngay sau biên phù hợp.
- [ ] Precision, rounding, timezone và normalization được xét.
- [ ] Decision rule và action có ID hoặc traceability.
- [ ] Rule ưu tiên và rule cộng dồn được kiểm tra.
- [ ] Các factor tương tác được liệt kê.
- [ ] Constraint có nguồn và phân biệt impossible với invalid.
- [ ] Pairwise/3-way/exhaustive được chọn theo rủi ro.
- [ ] Pairwise không bị dùng thay cho boundary testing.
- [ ] Combination coverage đi kèm expected result và assertion.
- [ ] Có test cho các tổ hợp từng gây defect hoặc có impact cao.
- [ ] Test dư thừa được đánh giá bằng subsumption.
- [ ] Parameterized test giữ traceability từng dataset.
- [ ] Test đang được thực thi và không bị skip/quarantine ngoài kiểm soát.
- [ ] Mock/fake không thay thế logic đang cần kiểm tra.
- [ ] Coverage map có trạng thái Covered, Partial, Missing, Invalid hoặc N/A.
- [ ] Mỗi khoảng trống có risk, owner và đề xuất test.
- [ ] Kết quả review được liên kết với requirement và test ID.

Rà soát tốt không nhằm tạo ra số lượng test lớn nhất. Nó xác định được lớp nào chưa có đại diện, biên nào chưa được kiểm tra và tương tác nào có thể làm thay đổi kết quả. Khi coverage map gắn với input thật, expected result, assertion và rủi ro, nhóm có thể bổ sung đúng test cần thiết, loại phần trùng lặp có căn cứ và giữ bộ test đủ nhỏ để chạy, hiểu và bảo trì.
