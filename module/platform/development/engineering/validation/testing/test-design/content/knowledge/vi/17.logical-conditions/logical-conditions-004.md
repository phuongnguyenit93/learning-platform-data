# Multiple condition coverage và số tổ hợp tăng theo điều kiện

## Mục tiêu

Một quyết định nghiệp vụ hoặc điều kiện trong chương trình thường được tạo từ nhiều điều kiện con kết hợp bằng `AND`, `OR`, `NOT` hoặc ngoặc. Kiểm thử một lần cho kết quả đúng và một lần cho kết quả sai chưa chắc đã xác minh được cách từng điều kiện con tương tác. Khi số điều kiện tăng, số tổ hợp giá trị có thể tăng rất nhanh; nếu không chọn tiêu chí bao phủ phù hợp, nhóm dễ bỏ sót nhánh quan trọng hoặc tạo một bộ test quá lớn, khó chạy và khó bảo trì.

Multiple Condition Coverage (MCC, bao phủ mọi tổ hợp điều kiện) yêu cầu kiểm tra mọi tổ hợp giá trị của các điều kiện con trong một quyết định. Với `n` điều kiện nhị phân độc lập, có `2^n` tổ hợp. MCC cung cấp bằng chứng rộng về tương tác giữa các điều kiện, nhưng chi phí tăng theo hàm mũ. Vì vậy, người thiết kế test cần hiểu chính xác MCC, phân biệt nó với decision coverage, condition coverage, MC/DC và pairwise testing, đồng thời biết cách giới hạn phạm vi bằng ràng buộc và ưu tiên rủi ro.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học tập trung vào cách phân rã biểu thức logic, lập bảng chân trị, tính số tổ hợp, chọn test data và assertion, xử lý tổ hợp bất khả thi, đánh giá ảnh hưởng của short-circuit evaluation và báo cáo độ bao phủ trung thực.

## 1. Điều kiện con và quyết định logic

Một biểu thức logic thường có hai lớp:

- **Điều kiện con (condition):** một mệnh đề nguyên tử có thể nhận giá trị đúng hoặc sai, ví dụ `is_member`, `cart_meets_minimum` hoặc `coupon_is_active`.
- **Quyết định (decision):** biểu thức kết hợp các điều kiện con và tạo ra kết quả cuối cùng, ví dụ cho phép áp dụng ưu đãi hay từ chối.

Ví dụ:

```text
eligible = is_member AND cart_meets_minimum AND coupon_is_active
```

Trong biểu thức trên có ba điều kiện con:

1. `is_member`: khách hàng có phải thành viên không?
2. `cart_meets_minimum`: giá trị giỏ hàng có đạt ngưỡng không?
3. `coupon_is_active`: mã ưu đãi có hiệu lực không?

Quyết định `eligible` chỉ đúng khi cả ba điều kiện đều đúng. Tuy nhiên, nếu chỉ kiểm tra trường hợp cả ba đúng và một trường hợp có ít nhất một điều kiện sai, nhóm chưa biết mọi tổ hợp khác nhau được xử lý ra sao.

### 1.1. Phân rã biểu thức thành điều kiện nguyên tử

Trước khi tính tổ hợp, hãy viết lại biểu thức thành các điều kiện có thể đánh giá độc lập. Tránh coi một biểu thức phức hợp là một điều kiện duy nhất nếu các thành phần bên trong có thể thay đổi riêng.

Ví dụ:

```text
can_cancel = is_order_owner AND account_is_active AND order_is_cancellable
```

Có ba điều kiện con. Nếu `order_is_cancellable` lại được tính từ `payment_is_pending OR before_carrier_handover`, cần xác định mục tiêu kiểm thử: xem biểu thức con đó là một condition ở mức hiện tại hay tiếp tục phân rã để kiểm tra các điều kiện sâu hơn. Phạm vi phải nhất quán với mục tiêu và cấu trúc được đo.

### 1.2. Điều kiện phải có định nghĩa và dữ liệu tạo được

Một condition như “khách hàng đủ điều kiện” chưa đủ cụ thể. Cần định nghĩa thành tiêu chí quan sát được, chẳng hạn thuộc hạng thành viên được phép. Với mỗi condition, xác định:

- Nguồn dữ liệu và kiểu dữ liệu.
- Cách xác định giá trị đúng/sai.
- Trường hợp biên hoặc trạng thái chưa xác định.
- Các condition có phụ thuộc nhau hay không.
- Cách tạo fixture để condition nhận được giá trị mong muốn.

Nếu condition không thể được điều khiển độc lập, ghi nhận quan hệ và ràng buộc thay vì giả định mọi tổ hợp đều có thể xảy ra.

## 2. Multiple Condition Coverage là gì?

MCC yêu cầu test suite thực thi mọi tổ hợp giá trị đúng/sai của các condition trong một decision. Với `n` condition nhị phân, số tổ hợp đầy đủ là:

`N = 2^n`

Ví dụ, với ba condition A, B và C, MCC cần cả tám tổ hợp. Với bốn condition cần 16 tổ hợp; với năm condition cần 32 tổ hợp.

MCC giúp kiểm tra tương tác giữa các condition. Nó đặc biệt hữu ích khi một decision có nhiều nhánh nghiệp vụ hoặc khi các điều kiện cùng sai có thể dẫn đến kết quả khác nhau, chẳng hạn thứ tự ưu tiên lý do từ chối.

### 2.1. Ví dụ biểu thức có ba condition

Giả sử quyết định được biểu diễn như sau:

```text
decision = (A AND B) OR C
```

Trong ví dụ nghiệp vụ:

- A: khách hàng là thành viên.
- B: giá trị giỏ hàng đạt ngưỡng.
- C: chiến dịch có quyền áp dụng ngoại lệ cho mọi khách hàng.

Quy tắc giả định là: khách hàng đủ điều kiện nếu vừa là thành viên vừa đạt ngưỡng, hoặc chiến dịch có ngoại lệ áp dụng. Khi `C = true`, quyết định được chấp nhận bất kể A và B. Đây là quy tắc minh họa; trong sản phẩm thực tế, quyền ngoại lệ cần được định nghĩa rõ.

### 2.2. Bảng chân trị đầy đủ

| Test | A | B | C | `(A AND B) OR C` | Kết quả |
|---|---|---|---|---|---|
| MCC-01 | False | False | False | False | Từ chối |
| MCC-02 | False | False | True | True | Chấp nhận |
| MCC-03 | False | True | False | False | Từ chối |
| MCC-04 | False | True | True | True | Chấp nhận |
| MCC-05 | True | False | False | False | Từ chối |
| MCC-06 | True | False | True | True | Chấp nhận |
| MCC-07 | True | True | False | True | Chấp nhận |
| MCC-08 | True | True | True | True | Chấp nhận |

Tám dòng đại diện cho mọi tổ hợp của ba condition. Bảng không chỉ có một kết quả đúng và một kết quả sai; nó cho thấy condition nào hoặc tổ hợp nào làm thay đổi quyết định.

### 2.3. Test case cần kiểm tra cả kết quả và tác động

Khi chuyển từng dòng bảng chân trị thành test case, cần ghi dữ liệu cụ thể. Ví dụ, `A = False` phải được tạo bằng một tài khoản không thuộc hạng thành viên; `B = True` phải dùng giỏ hàng có giá trị đạt ngưỡng; `C = True` phải bật đúng cấu hình ngoại lệ của chiến dịch.

Expected result không nên dừng ở `decision = true/false` nếu quyết định còn tạo tác động nghiệp vụ. Với trường hợp chấp nhận, kiểm tra ưu đãi được áp dụng đúng một lần và số tiền được tính đúng. Với trường hợp từ chối, kiểm tra lý do phù hợp và không thay đổi trạng thái hoặc giá trị đơn ngoài quy tắc.

## 3. Số tổ hợp tăng theo cấp số nhân

Với `n` condition nhị phân độc lập, mỗi condition có hai giá trị. Số tổ hợp là tích của số lựa chọn ở từng condition:

`2 × 2 × ... × 2 = 2^n`

Mỗi khi thêm một condition nhị phân độc lập, số tổ hợp tăng gấp đôi.

### 3.1. Bảng tăng trưởng

| Số condition nhị phân | Số tổ hợp MCC |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1.024 |
| 12 | 4.096 |
| 15 | 32.768 |
| 20 | 1.048.576 |

Ba condition thường có thể kiểm tra toàn bộ tổ hợp bằng một bảng nhỏ. Với mười condition, MCC đã cần 1.024 tổ hợp trước khi tính đến dữ liệu biên, trạng thái, môi trường và các biến thể khác. Với hai mươi condition, số tổ hợp có thể vượt khả năng chạy và bảo trì của một suite thông thường.

### 3.2. Condition nhiều giá trị

Nếu condition không chỉ có True/False mà có nhiều giá trị, số tổ hợp lý thuyết là tích số giá trị của từng condition.

Ví dụ:

- `account_status`: 3 giá trị (`ACTIVE`, `LOCKED`, `PENDING`).
- `payment_method`: 4 giá trị.
- `region_type`: 2 giá trị.

Số tổ hợp là `3 × 4 × 2 = 24`.

Không dùng `2^n` cho mọi trường hợp nhiều giá trị. Công thức `2^n` chỉ áp dụng khi có `n` condition nhị phân. Nếu mỗi condition có `v_i` giá trị, số tổ hợp đầy đủ là `v_1 × v_2 × ... × v_n`.

### 3.3. Số tổ hợp lý thuyết và số tổ hợp khả thi

Tích số lựa chọn tạo ra không gian tổ hợp lý thuyết. Trong hệ thống thực tế, có thể tồn tại ràng buộc khiến một số tổ hợp không thể xảy ra, chẳng hạn trạng thái tài khoản `LOCKED` không thể đồng thời có cờ `is_active = true` nếu hai trường được đồng bộ theo một quy tắc bắt buộc.

Phải phân biệt:

- **Tổ hợp khả thi:** có thể tạo ra theo mô hình dữ liệu và quy tắc hệ thống.
- **Tổ hợp bất khả thi:** vi phạm một ràng buộc đã được xác nhận.
- **Tổ hợp khó tạo:** có thể xảy ra nhưng môi trường hoặc fixture hiện tại chưa tạo được.

Tổ hợp khó tạo không phải tổ hợp bất khả thi. Không loại nó khỏi mẫu số chỉ vì việc tạo dữ liệu phức tạp.

## 4. Phân biệt MCC với các tiêu chí coverage khác

Các tiêu chí coverage khác nhau trả lời các câu hỏi khác nhau. Không nên dùng tên gọi thay thế cho nhau.

| Tiêu chí | Yêu cầu chính | Mức kiểm tra |
|---|---|---|
| Statement/Line coverage | Câu lệnh hoặc dòng được thực thi | Thực thi code |
| Decision/Branch coverage | Mỗi quyết định có kết quả True và False | Kết quả decision |
| Condition coverage | Mỗi condition riêng lẻ nhận True và False | Giá trị từng condition |
| Multiple Condition Coverage (MCC) | Mọi tổ hợp giá trị của các condition được thực thi | Tổ hợp đầy đủ |
| MC/DC | Mỗi condition chứng minh có thể độc lập làm thay đổi decision | Ảnh hưởng độc lập của condition |
| Pairwise coverage | Mọi cặp giá trị giữa các tham số được đại diện | Tương tác theo cặp |

### 4.1. MCC và decision coverage

Decision coverage chỉ yêu cầu kết quả cuối của decision đạt cả True và False. Với biểu thức `(A AND B) OR C`, một test `A=True, B=True, C=False` cho True và một test `A=False, B=False, C=False` cho False có thể đạt decision coverage. Nhưng hai test đó không bao phủ các tổ hợp còn lại.

MCC bao phủ tất cả tổ hợp của condition, do đó cũng thể hiện các kết quả decision có thể đạt được trong bảng. Tuy nhiên, chi phí của MCC cao hơn nhiều khi số condition tăng.

### 4.2. MCC và condition coverage

Condition coverage yêu cầu mỗi condition riêng lẻ nhận cả True và False ít nhất một lần. Nó không yêu cầu mọi tổ hợp.

Ví dụ, hai test sau đã làm A, B và C đều nhận cả True lẫn False:

| Test | A | B | C | Decision |
|---|---|---|---|---|
| CC-01 | False | False | False | False |
| CC-02 | True | True | True | True |

Condition coverage đạt 100% theo định nghĩa đơn giản này, nhưng chỉ hai trong tám tổ hợp đã chạy. Các tương tác như `A=False, B=True, C=False` chưa được kiểm tra.

### 4.3. MCC và MC/DC

MC/DC yêu cầu chứng minh mỗi condition có thể độc lập làm thay đổi kết quả decision, khi các condition khác được giữ ở giá trị phù hợp. MC/DC thường cần ít test hơn MCC, nhưng không bao phủ mọi tổ hợp.

Với `(A AND B) OR C`, có thể chọn các cặp test chứng minh ảnh hưởng độc lập:

| Mục tiêu | Test thứ nhất | Test thứ hai | Thay đổi được chứng minh |
|---|---|---|---|
| A ảnh hưởng decision | A=F, B=T, C=F → F | A=T, B=T, C=F → T | Chỉ A thay đổi, decision đổi |
| B ảnh hưởng decision | A=T, B=F, C=F → F | A=T, B=T, C=F → T | Chỉ B thay đổi, decision đổi |
| C ảnh hưởng decision | A=T, B=F, C=F → F | A=T, B=F, C=T → T | Chỉ C thay đổi, decision đổi |

Các cặp có thể dùng chung một số test. Ví dụ này có thể được bao phủ bằng bốn vector khác nhau: `F,T,F`; `T,T,F`; `T,F,F`; và `T,F,T`. Bộ test MCC vẫn cần đủ tám vector. Số test MC/DC thực tế phụ thuộc biểu thức, định nghĩa condition và các ràng buộc.

MC/DC không đơn giản là “mỗi condition có True và False”. Điều quan trọng là chứng minh từng condition độc lập làm đổi kết quả decision. Trong một số miền có yêu cầu assurance cao, MC/DC có quy tắc áp dụng và bằng chứng nghiêm ngặt hơn ví dụ minh họa này.

### 4.4. MCC và pairwise testing

Pairwise testing bảo đảm mọi cặp giá trị giữa các tham số xuất hiện ít nhất một lần trong suite. Nó giảm số test đáng kể khi có nhiều tham số, nhưng không bảo đảm mọi tổ hợp nhiều condition.

Với ba condition nhị phân, một bộ pairwise có thể bao phủ đủ mọi cặp A-B, A-C và B-C chỉ với một tập con các tổ hợp. Tập đó vẫn không nhất thiết có đủ tám tổ hợp MCC. Nếu lỗi chỉ xảy ra khi `A=True, B=False, C=True`, pairwise có thể bỏ lỡ tổ hợp đó tùy tập test được sinh.

Pairwise là lựa chọn giảm tổ hợp có kiểm soát, không phải một cách gọi khác của MCC. Các rule nhiều điều kiện có hậu quả cao vẫn cần test tổ hợp cụ thể.

## 5. Ví dụ thực tế: quyết định áp dụng ưu đãi

Giả sử quy tắc được phê duyệt trong ví dụ:

1. Khách hàng thuộc nhóm thành viên được phép sử dụng mã.
2. Giá trị giỏ hàng phải đạt ngưỡng tối thiểu.
3. Mã phải còn hiệu lực.
4. Nếu cả ba điều kiện đều đúng, hệ thống áp dụng mã giảm giá.

Biểu thức:

```text
can_apply = is_member AND cart_meets_minimum AND coupon_is_active
```

Đặt:

- A = `is_member`.
- B = `cart_meets_minimum`.
- C = `coupon_is_active`.

Với ba condition nhị phân, MCC có tám tổ hợp.

### 5.1. Bảng MCC cho quy tắc ưu đãi

| Rule | A: Thành viên | B: Đạt ngưỡng | C: Mã còn hạn | Chấp nhận mã? |
|---|---|---|---|---|
| R1 | Có | Có | Có | Có |
| R2 | Có | Có | Không | Không |
| R3 | Có | Không | Có | Không |
| R4 | Có | Không | Không | Không |
| R5 | Không | Có | Có | Không |
| R6 | Không | Có | Không | Không |
| R7 | Không | Không | Có | Không |
| R8 | Không | Không | Không | Không |

### 5.2. Chuyển rule thành dữ liệu test

Giả sử ngưỡng giỏ hàng là 300.000 đồng. Chọn giá trị đại diện rõ ràng để tránh vô tình kiểm tra thêm một biên chưa thuộc mục tiêu:

| Rule | Dữ liệu đại diện | Expected result |
|---|---|---|
| R1 | Thành viên; giỏ 350.000; mã còn hạn | Áp dụng mã và tính giảm giá theo tỷ lệ đã cấu hình |
| R2 | Thành viên; giỏ 350.000; mã hết hạn | Từ chối; lý do mã hết hạn theo hợp đồng |
| R3 | Thành viên; giỏ 250.000; mã còn hạn | Từ chối vì chưa đạt ngưỡng |
| R4 | Thành viên; giỏ 250.000; mã hết hạn | Từ chối theo thứ tự ưu tiên nếu có quy tắc; nếu không, expected result cần được làm rõ |
| R5 | Không phải thành viên; giỏ 350.000; mã còn hạn | Từ chối vì không đủ điều kiện thành viên |
| R6 | Không phải thành viên; giỏ 350.000; mã hết hạn | Từ chối theo quy tắc ưu tiên đã xác nhận |
| R7 | Không phải thành viên; giỏ 250.000; mã còn hạn | Từ chối theo quy tắc ưu tiên đã xác nhận |
| R8 | Không phải thành viên; giỏ 250.000; mã hết hạn | Từ chối theo quy tắc ưu tiên đã xác nhận |

Nếu hệ thống chỉ cần trả quyết định chấp nhận/từ chối và không có thông báo khác nhau, các rule R2–R8 có thể cùng trả kết quả từ chối. Nếu lý do hiển thị, audit log hoặc thứ tự ưu tiên là yêu cầu, cần kiểm tra các khác biệt đó bằng assertion riêng.

### 5.3. Test case chi tiết

**TC-MCC-PROMO-04 — Thành viên có giỏ dưới ngưỡng và mã hết hạn**

- **Mục tiêu:** Xác minh decision từ chối khi B và C cùng sai, đồng thời kiểm tra các tác động không được phép.
- **Rule:** R4.
- **Tiền điều kiện:** Tài khoản thuộc nhóm thành viên; đơn chưa áp dụng ưu đãi; mã ưu đãi đã hết hạn; ngưỡng tối thiểu là 300.000 đồng.
- **Dữ liệu:** Giá trị giỏ hàng 250.000 đồng; mã hết hạn theo đồng hồ kiểm thử.
- **Hành động:** Khách hàng áp dụng mã.
- **Kết quả kỳ vọng:** Mã không được áp dụng; phản hồi và lý do theo thứ tự ưu tiên đã được chủ nghiệp vụ xác nhận.
- **Assertion:** Giá trị giảm giá bằng 0; tổng tiền không bị giảm; trạng thái mã trên đơn không được đánh dấu đã sử dụng; không tạo giao dịch ưu đãi.
- **Bằng chứng:** Response, giá trị đơn trước/sau, trạng thái mã và bản ghi sử dụng mã nếu có.

Test case này chứng minh một tổ hợp cụ thể được thực thi. Nếu chỉ kiểm tra R1 và R2, nhóm chưa biết hệ thống xử lý thế nào khi điều kiện ngưỡng và hiệu lực cùng không đạt.

## 6. Tổ hợp bất khả thi và ràng buộc giữa các condition

MCC đầy đủ trên tất cả condition độc lập có thể tạo ra nhiều tổ hợp không thể xảy ra trong miền nghiệp vụ. Trước khi loại một tổ hợp, phải xác minh ràng buộc và lưu căn cứ.

### 6.1. Ràng buộc loại trừ lẫn nhau

Ví dụ, `payment_status` là enum đơn trị với các giá trị `PENDING`, `PAID`, `FAILED`. Ba giá trị này không thể cùng đúng tại một thời điểm. Nếu biểu diễn chúng thành ba condition boolean độc lập, có tám tổ hợp nhưng nhiều tổ hợp vi phạm tính đơn trị.

Nên mô hình hóa enum như một condition nhiều giá trị hoặc dùng ràng buộc `exactly one` thay vì tạo các cờ độc lập mà không mô tả quan hệ.

### 6.2. Ràng buộc phụ thuộc

Ví dụ, `is_admin = true` có thể yêu cầu tài khoản đã được xác thực. Khi đó tổ hợp `is_admin = true` và `is_authenticated = false` có thể không hợp lệ theo mô hình, nhưng chỉ được loại nếu hệ thống và nguồn dữ liệu bảo đảm điều này.

Nếu dữ liệu không đáng tin hoặc có thể bị giả mạo, chính tổ hợp tưởng như bất khả thi có thể là đầu vào đối kháng cần kiểm thử. Ràng buộc dữ liệu hợp lệ không nhất thiết loại bỏ nhu cầu kiểm tra bảo mật.

### 6.3. Cách ghi nhận tổ hợp không khả thi

Với mỗi tổ hợp bị loại, ghi:

- Vector condition cụ thể.
- Quy tắc hoặc ràng buộc khiến nó bất khả thi.
- Nguồn xác nhận: schema, state model, business rule hoặc invariant.
- Cách kiểm tra ràng buộc được bảo vệ ở tầng thích hợp.
- Người xác nhận và phiên bản nguồn nếu quy trình yêu cầu.

Không ghi “không xảy ra trong thực tế” làm lý do duy nhất. Tần suất thấp không đồng nghĩa bất khả thi.

### 6.4. Phân biệt bất khả thi với không tạo được trong môi trường

Nếu một tổ hợp có thể xảy ra nhưng test environment không thể tạo dữ liệu, đó là khoảng trống môi trường hoặc fixture. Ghi trạng thái blocked và cách xử lý, không xóa tổ hợp khỏi mẫu số MCC.

## 7. Short-circuit evaluation và ảnh hưởng đến coverage

Trong một số ngôn ngữ, biểu thức `AND` và `OR` dùng short-circuit evaluation: hệ thống có thể dừng đánh giá khi đã biết kết quả cuối.

Ví dụ:

```text
if A AND B:
    allow()
```

Khi `A = false`, runtime có thể không đánh giá B. Điều này có hai ý nghĩa:

- Vector đầu vào có thể gán giá trị cho cả A và B.
- Nhưng điều kiện B có thể không được thực thi trong lần chạy đó.

Vì vậy, cần phân biệt tổ hợp giá trị được đưa vào với việc condition thực sự được đánh giá. Một công cụ có thể đo condition coverage hoặc decision coverage theo cách chịu ảnh hưởng của short-circuit.

### 7.1. Thiết kế test để condition được đánh giá

Nếu cần chứng minh một condition được đánh giá ở cả hai giá trị, chọn các vector khiến luồng thực thi đi tới condition đó. Ví dụ, với `A AND B`, cần một test có A đúng để B được đánh giá; đồng thời dùng các vector phù hợp để decision nhận cả True và False.

Không giả định rằng một dòng code đã chạy thì tất cả condition bên trong đều đã được đánh giá.

### 7.2. Tác động của thứ tự điều kiện

Với biểu thức `A AND B AND C`, nếu A sai thì B và C có thể không được đánh giá. Thứ tự có thể ảnh hưởng đến hiệu năng, lỗi phát sinh và side effect nếu condition có gọi hàm hoặc truy cập dependency.

Condition dùng trong decision nên ưu tiên là phép kiểm tra không có side effect. Nếu điều kiện có thể ném lỗi hoặc gọi dịch vụ, cần xem xét thứ tự thực thi như một phần của hợp đồng và test riêng khi cần.

### 7.3. Không thay đổi code chỉ để đạt một con số coverage

Không nên viết lại biểu thức hoặc tắt short-circuit chỉ để công cụ báo condition coverage cao hơn. Trước hết xác định tiêu chí yêu cầu, hành vi cần kiểm tra và cách đo phù hợp. Thay đổi code phải dựa trên yêu cầu kỹ thuật và đánh giá rủi ro.

## 8. Cách kiểm soát bùng nổ tổ hợp

Khi số condition tăng, cần chọn chiến lược theo mức đảm bảo cần thiết. Không phải quyết định nào cũng cần MCC toàn phần.

### 8.1. Chỉ giữ condition làm thay đổi quyết định

Rà soát biểu thức và loại khỏi decision những biến không ảnh hưởng đến kết quả hoặc thuộc phần xử lý khác. Điều kiện không ảnh hưởng không nên được tính vào không gian MCC của decision đó.

Không loại condition chỉ vì nó hiếm gặp hoặc khó tạo dữ liệu. Hãy chứng minh nó không ảnh hưởng decision hoặc chuyển nó sang một decision khác có phạm vi riêng.

### 8.2. Tách decision lớn thành các quyết định nhỏ

Một quy trình có thể chứa nhiều quyết định tuần tự. Ví dụ:

1. Xác thực danh tính.
2. Kiểm tra quyền.
3. Kiểm tra điều kiện nghiệp vụ.
4. Tính kết quả.

Tách mô hình theo ranh giới nghiệp vụ có thể làm rõ trách nhiệm và giảm không gian tổ hợp trong từng decision. Tuy nhiên, cần thêm test tích hợp cho tương tác giữa các decision nếu có phụ thuộc.

Không tách chỉ để giảm số lượng test nếu điều kiện thực tế tương tác trong cùng một quyết định và tương tác đó là nguồn rủi ro.

### 8.3. Dùng MC/DC khi mục tiêu là ảnh hưởng độc lập

Nếu yêu cầu là chứng minh mỗi condition có thể độc lập làm thay đổi kết quả decision, MC/DC có thể phù hợp hơn MCC toàn phần. Nó thường giảm số test nhưng vẫn cần thiết kế cặp dữ liệu chứng minh tính độc lập.

MC/DC không thay thế MCC nếu yêu cầu cụ thể đòi hỏi mọi tổ hợp. Ghi rõ tiêu chí được chọn và lý do.

### 8.4. Dùng pairwise khi rủi ro tương tác chủ yếu ở cấp cặp

Pairwise có thể giảm test cho nhiều tham số cấu hình hoặc môi trường. Chỉ dùng khi rủi ro và kiến thức miền cho thấy tương tác bậc cao ít quan trọng hoặc được bao phủ bằng test bổ sung.

Nếu có một rule phụ thuộc ba condition cùng đúng hoặc cùng sai, thêm test cho tổ hợp đó dù pairwise đã bao phủ mọi cặp.

### 8.5. Dùng risk-based selection

Ưu tiên tổ hợp có:

- Hậu quả cao về tiền, quyền, dữ liệu hoặc an toàn.
- Lịch sử lỗi hoặc vừa thay đổi.
- Nhiều điều kiện tương tác.
- Điều kiện biên hoặc trạng thái chuyển tiếp.
- Khả năng tạo side effect không thể đảo ngược.
- Tác động đến nhiều người dùng hoặc hệ thống phụ thuộc.

Ghi rõ các tổ hợp chưa kiểm tra và rủi ro còn lại. Không báo MCC 100% nếu chỉ chạy tập con theo rủi ro.

### 8.6. Dùng bảng quyết định và don't-care có kiểm soát

Nếu một condition không ảnh hưởng đến action của một rule, có thể dùng dấu `-` (don't care) để gộp các cột. Nhưng điều này chỉ đúng khi kết quả quan sát, thông báo, side effect và yêu cầu truy vết không thay đổi theo condition đó.

Don't-care trong bảng quyết định giúp biểu diễn rule gọn hơn; nó không chứng minh mọi tổ hợp đã được thực thi. Nếu mục tiêu là MCC, vẫn phải xác định các vector khả thi đã chạy.

## 9. Chọn dữ liệu và assertion cho mỗi tổ hợp

Một bảng chân trị chỉ ghi True/False. Test case thực tế cần dữ liệu có thể tạo được và assertion có khả năng phát hiện lỗi.

### 9.1. Ánh xạ True/False sang dữ liệu cụ thể

Ví dụ cho rule ưu đãi:

| Condition | True | False |
|---|---|---|
| `is_member` | Tài khoản có hạng thành viên được phép | Tài khoản không thuộc nhóm được phép |
| `cart_meets_minimum` | Giá trị giỏ cao hơn ngưỡng rõ ràng | Giá trị giỏ thấp hơn ngưỡng rõ ràng |
| `coupon_is_active` | Mã còn hiệu lực ở thời điểm test | Mã đã hết hiệu lực ở thời điểm test |

Để kiểm tra MCC, giá trị đại diện nên nằm rõ trong lớp. Sau đó bổ sung BVA riêng cho giỏ đúng ngưỡng và thời điểm mã hết hạn.

### 9.2. Giữ các yếu tố ngoài mục tiêu ổn định

Khi kiểm tra một vector, các điều kiện không thuộc decision cần được giữ ở trạng thái hợp lệ và ổn định. Ví dụ, nếu kiểm tra tư cách thành viên, bảo đảm tài khoản đã đăng nhập, giỏ có cấu trúc hợp lệ và hệ thống thanh toán sẵn sàng.

Nếu môi trường hoặc dependency tạo ra điều kiện ngoài dự kiến, test có thể không đi tới decision đang kiểm tra. Dùng fixture hoặc simulator có kiểm soát và ghi bằng chứng trạng thái đầu.

### 9.3. Assertion cho decision và tác động

Với mỗi tổ hợp, xác minh:

- Kết quả decision đúng.
- Mã hoặc lý do phản hồi đúng nếu hợp đồng yêu cầu.
- Dữ liệu nghiệp vụ được thay đổi đúng hoặc giữ nguyên.
- Side effect phải xảy ra hoặc không được xảy ra.
- Không tạo tác động lặp.
- Trạng thái cuối phù hợp với quy tắc.

Không chỉ assert một biến boolean nếu decision dẫn đến hành động thực tế như cấp quyền, áp dụng giảm giá, phê duyệt hoặc thu tiền.

### 9.4. Expected result phải độc lập

Không gọi lại chính biểu thức trong SUT để tính expected result. Nếu code đang kiểm tra `A && B || C`, test không nên dùng lại hàm `evaluateEligibility()` làm oracle duy nhất.

Có thể lấy expected result từ bảng chân trị đã review, quy tắc được phê duyệt hoặc dữ liệu chuẩn. Với logic phức tạp, dùng một bảng độc lập hoặc kiểm tra thuộc tính đã được xác nhận.

## 10. Quy trình thiết kế test theo MCC

### Bước 1: Chọn decision và xác định phạm vi

Xác định một quyết định cụ thể trong yêu cầu, API hoặc đoạn logic. Ghi requirement ID, phiên bản, mục tiêu và ranh giới điều kiện.

### Bước 2: Phân rã condition nguyên tử

Liệt kê từng condition, kiểu giá trị, nguồn dữ liệu và định nghĩa True/False. Làm rõ biểu thức và thứ tự ưu tiên bằng ngoặc khi cần.

### Bước 3: Xác định phụ thuộc và ràng buộc

Kiểm tra condition có độc lập hay có quan hệ logic, trạng thái hoặc dữ liệu. Ghi các tổ hợp bất khả thi và nguồn xác nhận.

### Bước 4: Tính số tổ hợp

Với `n` condition nhị phân độc lập, tính `2^n`. Nếu có condition nhiều giá trị, dùng tích số lựa chọn. Dùng con số này để đánh giá khả năng thực thi và chọn tiêu chí phù hợp.

### Bước 5: Lập bảng chân trị hoặc decision table

Liệt kê các vector condition, kết quả decision và action. Với biểu thức phức tạp, tính từng phần để tránh sai bảng.

### Bước 6: Chọn tiêu chí coverage

Quyết định có cần MCC toàn phần, MC/DC, pairwise, decision/condition coverage hoặc tập con theo rủi ro. Ghi lý do và giới hạn.

### Bước 7: Tạo dữ liệu cụ thể

Ánh xạ mỗi vector được chọn thành tài khoản, trạng thái, giá trị, cấu hình hoặc thời điểm có thể tái lập. Dùng EP/BVA cho condition dạng khoảng hoặc số.

### Bước 8: Viết expected result và assertion

Kiểm tra decision, output, trạng thái, dữ liệu và side effect. Lấy oracle từ nguồn độc lập.

### Bước 9: Thực thi và thu bằng chứng

Ghi vector thực tế, dữ liệu, kết quả quan sát, trạng thái test và bằng chứng. Xác minh test đã thật sự tạo đúng giá trị condition.

### Bước 10: Báo cáo khoảng trống

Liệt kê vector đã chạy, vector khả thi chưa chạy, vector bất khả thi, test bị blocked và rủi ro còn lại. Không dùng một tỷ lệ không có mẫu số rõ ràng.

## 11. Ví dụ nhiều condition hơn và cách chọn tiêu chí

Giả sử một thao tác cập nhật hồ sơ chỉ được phép khi:

`allowed = authenticated AND (is_owner OR is_admin) AND account_active AND not_locked`

Có năm condition nhị phân: `authenticated`, `is_owner`, `is_admin`, `account_active`, `not_locked`. Nếu xem chúng độc lập về mặt đầu vào, MCC đầy đủ cần `2^5 = 32` vector.

Tuy nhiên, có thể tồn tại ràng buộc: người dùng chưa xác thực không thể được xác định là chủ sở hữu theo dữ liệu phiên tin cậy; tài khoản `LOCKED` có thể đồng thời có `account_active = true` nếu hai khái niệm được tách biệt (tài khoản còn tồn tại nhưng bị khóa đăng nhập). Cần làm rõ ý nghĩa trước khi loại tổ hợp.

### 11.1. Vì sao chỉ test từng condition riêng là chưa đủ

Nếu suite có các test:

- Chưa xác thực.
- Đã xác thực.
- Chủ sở hữu.
- Quản trị viên.
- Tài khoản active.
- Tài khoản locked.

thì mỗi condition có thể đã nhận cả hai giá trị. Nhưng điều đó không chứng minh các tổ hợp giữa quyền sở hữu, quyền quản trị, xác thực và trạng thái tài khoản được xử lý đúng.

### 11.2. Chọn tập test theo rủi ro

Nếu không thể chạy đủ 32 vector, có thể ưu tiên:

- Người dùng xác thực, là chủ sở hữu, tài khoản active và không bị khóa: cho phép.
- Người dùng xác thực, không phải chủ sở hữu, không phải admin: từ chối.
- Người dùng xác thực, là admin, tài khoản active: cho phép theo chính sách.
- Người dùng không xác thực nhưng có dữ liệu giả mạo `is_owner`: từ chối.
- Người dùng là chủ sở hữu nhưng tài khoản bị khóa: từ chối nếu chính sách khóa áp dụng.
- Người dùng không phải chủ sở hữu nhưng là admin: kiểm tra phạm vi admin theo quy tắc.
- Tài khoản active nhưng bị khóa thao tác: xác minh guard `not_locked`.

Tập này không phải MCC đầy đủ. Báo cáo phải gọi đúng là tập kiểm thử theo rủi ro hoặc một tiêu chí kết hợp, nêu rõ số vector khả thi đã chạy và phần chưa bao phủ.

## 12. Đo lường và báo cáo MCC

Một báo cáo MCC cần xác định rõ:

- Decision và danh sách condition được tính.
- Mỗi condition có bao nhiêu giá trị.
- Tổng số tổ hợp lý thuyết.
- Số tổ hợp khả thi theo ràng buộc.
- Số vector đã thực thi.
- Số vector bị loại và căn cứ.
- Số vector bị blocked do môi trường hoặc dữ liệu.
- Kết quả assertion và bằng chứng.

### 12.1. Công thức coverage

Với tập condition nhị phân, có thể báo cáo:

`MCC coverage = số tổ hợp khả thi đã thực thi / tổng số tổ hợp khả thi × 100%`

Mẫu số cần được xác định theo mô hình ràng buộc đã được review. Nếu không có tổ hợp bất khả thi, mẫu số chính là `2^n`. Nếu có ràng buộc, ghi rõ cách xác định tập khả thi.

Không tính vector chỉ được tạo trong test data nhưng không thực thi đến decision. Không tính test bị blocked như đã bao phủ. Test case được viết nhưng chưa chạy là trạng thái thiết kế, chưa phải bằng chứng thực thi.

### 12.2. Ví dụ báo cáo cho ba condition

| Trạng thái | Số tổ hợp |
|---|---:|
| Tổng tổ hợp lý thuyết | 8 |
| Tổ hợp bất khả thi đã xác nhận | 1 |
| Tổ hợp khả thi | 7 |
| Tổ hợp khả thi đã thực thi | 6 |
| Tổ hợp khả thi chưa thực thi | 1 |
| MCC coverage | 6/7 = 85,7% |

Các con số là ví dụ. Cần liệt kê vector bất khả thi và căn cứ cụ thể; không chỉ ghi số lượng. Nếu một trong bảy tổ hợp chưa chạy do môi trường, báo rõ trạng thái blocked.

### 12.3. Báo cáo assertion riêng với MCC

Không suy ra assertion coverage từ MCC coverage. Có thể bổ sung một review matrix:

| Rule | Đã thực thi? | Decision assertion | Side effect assertion | Bằng chứng |
|---|---|---|---|---|
| R1 | Có | Đạt | Đạt | Response và dữ liệu đơn |
| R2 | Có | Đạt | Chưa đủ | Chưa kiểm tra trạng thái mã |
| R3 | Có | Đạt | Đạt | Response và tổng tiền |

Ví dụ cho thấy một rule có thể đã được thực thi nhưng assertion chưa đủ. Báo cáo nên giữ riêng hai góc nhìn.

## 13. Lỗi thường gặp khi áp dụng MCC

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm condition coverage với MCC | Bỏ sót nhiều tổ hợp | Lập bảng chân trị và đếm vector đã chạy |
| Nhầm pairwise với MCC | Tưởng đã kiểm tra mọi tổ hợp | Ghi đúng tiêu chí và bổ sung tổ hợp rủi ro cao |
| Không phân rã condition nguyên tử | Mẫu số sai và khó kiểm soát | Xác định rõ condition theo decision |
| Giả định mọi condition độc lập | Tạo vector không thể xảy ra hoặc loại nhầm vector hợp lệ | Mô hình hóa phụ thuộc và constraint |
| Coi dữ liệu khó tạo là bất khả thi | Che giấu khoảng trống môi trường | Ghi blocked và xử lý fixture |
| Không xét short-circuit | Condition có thể chưa được đánh giá | Chọn vector phù hợp và hiểu cách công cụ đo |
| Chỉ assert kết quả boolean | Bỏ sót side effect sai | Kiểm tra trạng thái, dữ liệu và tác động liên quan |
| Expected result dùng lại logic SUT | Cùng sai nhưng test vẫn pass | Dùng oracle độc lập |
| Tạo tất cả tổ hợp mà không ưu tiên | Suite quá lớn và khó bảo trì | Chọn MCC, MC/DC, pairwise hoặc risk-based theo mục tiêu |
| Loại vector mà không ghi căn cứ | Coverage bị báo cao sai | Lưu constraint và nguồn xác nhận |
| Báo MCC 100% trên tập con | Người đọc hiểu sai bằng chứng | Ghi mẫu số, vector khả thi và giới hạn |

## 14. Checklist trước khi chốt bộ test điều kiện logic

- [ ] Decision và requirement nguồn được xác định rõ.
- [ ] Mỗi condition nguyên tử có định nghĩa True/False và dữ liệu tạo được.
- [ ] Biểu thức logic và thứ tự ưu tiên toán tử được viết rõ bằng ngoặc khi cần.
- [ ] Số condition và số tổ hợp lý thuyết được tính chính xác.
- [ ] Condition nhiều giá trị dùng công thức tích số lựa chọn thay vì `2^n` một cách máy móc.
- [ ] Các phụ thuộc và tổ hợp bất khả thi có căn cứ được xác nhận.
- [ ] MCC được phân biệt với decision, condition, MC/DC và pairwise coverage.
- [ ] Short-circuit evaluation được xem xét khi đo việc condition thực sự được đánh giá.
- [ ] Tiêu chí coverage được chọn theo yêu cầu và rủi ro.
- [ ] Vector được chọn ánh xạ thành dữ liệu có thể tái lập.
- [ ] Assertion kiểm tra kết quả decision và tác động nghiệp vụ cần thiết.
- [ ] Expected result đến từ oracle độc lập.
- [ ] Giá trị biên được kiểm tra riêng khi condition phụ thuộc ngưỡng.
- [ ] Vector đã chạy, chưa chạy, bất khả thi và blocked được báo cáo riêng.
- [ ] Khoảng trống và rủi ro còn lại được ghi nhận trung thực.

MCC giúp nhóm nhìn thấy toàn bộ tổ hợp giá trị của các điều kiện trong một quyết định, nhờ đó phát hiện những tương tác mà kiểm tra riêng từng condition có thể bỏ lỡ. Tuy nhiên, số tổ hợp tăng theo `2^n` với các condition nhị phân độc lập, nên cần chọn tiêu chí bao phủ phù hợp với mức rủi ro và khả năng thực thi. Dù dùng MCC toàn phần hay một tập con theo MC/DC, pairwise hoặc risk-based testing, mỗi test vẫn cần dữ liệu cụ thể, oracle độc lập, assertion có ý nghĩa và báo cáo rõ phần hành vi đã được kiểm tra.
