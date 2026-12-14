# Câu lệnh, nhánh và đường đi: các góc nhìn về cấu trúc mã

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích kiểm thử cấu trúc (structural testing) và mối quan hệ của nó với kiểm thử hộp trắng.
2. Phân biệt bao phủ câu lệnh, bao phủ nhánh/quyết định, bao phủ điều kiện và bao phủ đường đi.
3. Đọc luồng điều khiển của một đoạn mã để nhận diện điểm rẽ nhánh, đường đi và trường hợp biên.
4. Thiết kế dữ liệu và test case nhằm thực hiện các câu lệnh, kết quả quyết định và đường đi quan trọng.
5. Sử dụng độ phức tạp chu trình để ước lượng số đường đi độc lập cần xem xét.
6. Diễn giải đúng báo cáo code coverage, nhận diện giới hạn của phần trăm bao phủ và kết hợp kiểm thử cấu trúc với kiểm thử theo yêu cầu.

## 1. Vì sao cần nhìn vào cấu trúc mã?

Một ca kiểm thử có thể đi qua luồng mua hàng thành công và xác nhận người dùng nhận được mã đơn. Nhưng trong mã nguồn vẫn có thể tồn tại một nhánh xử lý hết hàng chưa từng được chạy, một điều kiện từ chối thanh toán chưa được kiểm tra hoặc một đường xử lý lỗi chỉ xuất hiện khi dịch vụ phụ thuộc timeout.

Kiểm thử theo yêu cầu trả lời câu hỏi: **Hệ thống có thực hiện đúng điều người dùng và nghiệp vụ cần không?** Kiểm thử cấu trúc trả lời một câu hỏi khác: **Những phần nào của logic và luồng điều khiển trong mã đã được thực thi bởi các test?**

**Kiểm thử cấu trúc (structural testing)** thiết kế hoặc đánh giá test dựa trên cấu trúc bên trong của phần mềm, chẳng hạn câu lệnh, nhánh, điều kiện, luồng điều khiển và đường đi. Vì người kiểm thử cần hiểu cấu trúc mã hoặc mô hình điều khiển, cách tiếp cận này thường được gọi là kiểm thử hộp trắng (white-box testing).

Ví dụ, một hàm tính phí giao hàng có ba trường hợp:

- Đơn đạt ngưỡng miễn phí giao.
- Đơn chưa đạt ngưỡng và thuộc khu vực xa.
- Đơn chưa đạt ngưỡng và thuộc khu vực thông thường.

Chỉ kiểm tra một đơn miễn phí giao có thể xác minh một nhánh, nhưng hai nhánh còn lại vẫn chưa được thực thi. Nhìn vào cấu trúc giúp nhận ra những đường xử lý cần dữ liệu riêng.

### 1.1. Kiểm thử cấu trúc bổ sung cho kiểm thử chức năng

| Góc nhìn | Câu hỏi chính | Cơ sở thiết kế |
| --- | --- | --- |
| Kiểm thử chức năng/hộp đen | Hệ thống có đáp ứng yêu cầu và quy tắc không? | Yêu cầu, tiêu chí chấp nhận, quy trình và hợp đồng. |
| Kiểm thử cấu trúc/hộp trắng | Các câu lệnh, nhánh, điều kiện và đường đi nào đã được thực thi? | Mã nguồn, sơ đồ luồng điều khiển và cấu trúc thành phần. |

Hai góc nhìn không thay thế nhau. Một test có thể thực thi mọi câu lệnh nhưng vẫn không phát hiện lỗi nghiệp vụ nếu expected result sai. Ngược lại, một test chức năng có thể phát hiện sai lệch ở giao diện mà không cho biết nhánh nội bộ nào chưa được kiểm tra.

### 1.2. Khi nào nên dùng góc nhìn cấu trúc?

- Khi kiểm tra logic có nhiều nhánh, điều kiện lồng nhau hoặc xử lý ngoại lệ.
- Khi muốn tìm đoạn mã chưa được thực thi bởi bộ test.
- Khi đánh giá rủi ro ở logic phân quyền, tính tiền, trạng thái hoặc xử lý lỗi.
- Khi bổ sung test cho thay đổi mã nguồn.
- Khi cần hiểu vì sao một test hiện có chưa đi qua nhánh quan trọng.
- Khi đánh giá mức bao phủ mã trong CI.

Kiểm thử cấu trúc đặc biệt hữu ích ở cấp độ thành phần và tích hợp, nhưng cũng có thể áp dụng ở các cấp độ khác khi có quyền truy cập cấu trúc hoặc mô hình triển khai.

## 2. Câu lệnh, quyết định, nhánh và đường đi

Trước khi đo bao phủ, cần hiểu các đơn vị cấu trúc được xem xét.

### 2.1. Câu lệnh (statement)

Câu lệnh là một đơn vị thực thi trong chương trình, chẳng hạn phép gán, lời gọi hàm, câu lệnh trả về hoặc thao tác cập nhật trạng thái.

Ví dụ:

~~~python
fee = 30000
total = subtotal + fee
return total
~~~

Đoạn mã có ba câu lệnh thực thi. Nếu test chạy qua cả ba, chúng được tính là đã được bao phủ theo cách đo câu lệnh của công cụ.

### 2.2. Quyết định (decision)

Quyết định là biểu thức điều khiển có kết quả logic, thường quyết định chương trình đi theo hướng nào. Ví dụ:

~~~python
if stock >= requested:
    reserve_stock()
else:
    reject_order()
~~~

Biểu thức so sánh tồn kho và số lượng yêu cầu là một quyết định. Nó có hai kết quả: True và False.

### 2.3. Nhánh (branch)

Nhánh là một hướng đi có thể được chọn từ cấu trúc điều khiển. Với câu lệnh if/else, có nhánh đúng và nhánh sai. Với switch/match, các nhánh có thể tương ứng với từng trường hợp. Vòng lặp cũng có các hướng điều khiển như tiếp tục lặp hoặc thoát.

Trong nhiều công cụ, bao phủ nhánh và bao phủ quyết định được dùng gần như đồng nghĩa: mọi kết quả của mỗi quyết định phải được thực hiện. Một số công cụ hoặc tiêu chuẩn phân biệt cách đếm nhánh với decision outcome; cần đọc định nghĩa của công cụ đang dùng để diễn giải đúng mẫu số.

### 2.4. Đường đi (path)

Đường đi là chuỗi các nút và cạnh trong luồng điều khiển mà chương trình có thể đi qua từ điểm vào đến điểm ra. Một đường đi có thể bao gồm nhiều quyết định liên tiếp.

Ví dụ:

~~~python
if is_member:
    apply_member_discount()

if has_coupon:
    apply_coupon()

finalize_order()
~~~

Các tổ hợp nhánh có thể tạo ra bốn đường đi:

1. Thành viên, có mã giảm.
2. Thành viên, không có mã giảm.
3. Không phải thành viên, có mã giảm.
4. Không phải thành viên, không có mã giảm.

Với hai quyết định độc lập, mỗi quyết định có hai kết quả, số tổ hợp đường đi tối đa theo cấu trúc đơn giản này là 2^2 = 4. Khi có nhiều quyết định, số tổ hợp tăng nhanh; vòng lặp có thể tạo số đường đi không giới hạn nếu không giới hạn số lần lặp.

## 3. Mô hình luồng điều khiển

Đồ thị luồng điều khiển (control-flow graph, CFG) biểu diễn cấu trúc chương trình bằng:

- **Nút (node):** một câu lệnh, nhóm câu lệnh hoặc điểm điều khiển.
- **Cạnh (edge):** hướng chuyển từ nút này sang nút khác.
- **Điểm vào/ra:** nơi luồng thực thi bắt đầu hoặc kết thúc.
- **Nút quyết định:** nơi luồng có nhiều hướng tiếp theo.

Ví dụ:

~~~mermaid
flowchart TD
    A["Bắt đầu"] --> B["Đọc tồn kho và số lượng yêu cầu"]
    B --> C{"Tồn kho đủ?"}
    C -->|"Có"| D["Giữ hàng"]
    C -->|"Không"| E["Từ chối đơn"]
    D --> F["Trả kết quả"]
    E --> F
    F --> G["Kết thúc"]
~~~

Đồ thị cho thấy một quyết định tạo hai nhánh. Để bao phủ cả hai kết quả, cần ít nhất một test đi qua nhánh giữ hàng và một test đi qua nhánh từ chối, với dữ liệu thỏa các tiền điều kiện tương ứng.

### 3.1. Từ mã nguồn đến test data

Với điều kiện stock >= requested:

| Tồn kho | Số lượng yêu cầu | Kết quả điều kiện | Nhánh |
| ---: | ---: | --- | --- |
| 5 | 2 | True | Giữ hàng |
| 5 | 5 | True | Giữ đúng số lượng còn lại |
| 5 | 6 | False | Từ chối |

Chọn dữ liệu ở hai phía của điều kiện giúp thực thi cả hai nhánh. Tuy nhiên, phải kiểm tra thêm quy tắc khác như số lượng yêu cầu có hợp lệ hay không; nếu quantity=0 bị từ chối ở một điều kiện trước đó, test có thể không bao giờ tới quyết định tồn kho.

### 3.2. Nhánh không khả thi

Không phải mọi đường kết hợp trong đồ thị đều có thể xảy ra với dữ liệu hợp lệ. Một đường đi được gọi là không khả thi (infeasible path) nếu không có đầu vào nào thỏa tất cả điều kiện của nó.

Ví dụ:

~~~python
if quantity > 0:
    if quantity < 0:
        reject_order()
~~~

Nhánh bên trong không thể được đi tới với cùng giá trị quantity vì điều kiện đầu yêu cầu quantity lớn hơn 0, trong khi điều kiện sau yêu cầu nhỏ hơn 0. Công cụ có thể báo phần mã chưa được bao phủ, nhưng không thể tạo test hợp lệ để thực thi nhánh đó. Cần xác định đây là mã thừa, điều kiện mâu thuẫn hay mô hình đo có giới hạn; không tạo dữ liệu giả để ép test đi qua một trạng thái không thể xảy ra.

## 4. Bao phủ câu lệnh (statement coverage)

Bao phủ câu lệnh đo tỷ lệ câu lệnh thực thi đã được chạy ít nhất một lần trong bộ test.

\[
\text{Statement coverage} =
\frac{\text{Số câu lệnh thực thi đã chạy}}
{\text{Tổng số câu lệnh thực thi được đo}}
\times 100\%
\]

### 4.1. Ví dụ

~~~python
def notify_if_urgent(urgent):
    if urgent:
        send_alert()
    record_audit()
    return "done"
~~~

Giả sử chỉ có test urgent=True:

- Điều kiện if urgent được đánh giá.
- send_alert() được thực thi.
- record_audit() được thực thi.
- return "done" được thực thi.

Tất cả câu lệnh thực thi trong ví dụ đều đã chạy, nên statement coverage có thể đạt 100%. Nhưng nhánh urgent=False chưa được thực hiện.

### 4.2. Ưu điểm và giới hạn

Ưu điểm:

- Dễ hiểu và thường dễ thu thập bằng công cụ.
- Giúp tìm đoạn mã chưa từng được chạy.
- Hữu ích như một chỉ báo ban đầu khi xây dựng bộ test.

Giới hạn:

- Không chứng minh mọi kết quả quyết định đã được thử.
- Không chứng minh expected result đúng.
- Không bảo đảm các điều kiện biên hoặc dữ liệu bất thường đã được kiểm tra.
- Một câu lệnh có thể chạy nhưng assertion yếu hoặc không có assertion nào xác minh kết quả.

Vì vậy, 100% statement coverage không có nghĩa 100% chất lượng hoặc không còn defect.

## 5. Bao phủ nhánh và quyết định (branch/decision coverage)

Bao phủ nhánh kiểm tra xem mọi kết quả có thể của quyết định hoặc mọi nhánh theo định nghĩa công cụ đã được thực thi hay chưa.

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh được đo}}
\times 100\%
\]

### 5.1. Ví dụ một nhánh chưa được chạy

Với hàm notify_if_urgent:

- Test A: urgent=True đi qua nhánh gọi send_alert().
- Test B: urgent=False bỏ qua nhánh đó và tiếp tục ghi audit.

Chỉ có Test A có thể đạt 100% statement coverage, nhưng branch coverage mới đạt một trong hai nhánh. Thêm Test B giúp bao phủ cả True và False.

### 5.2. Ví dụ hàm tính phí giao

~~~python
def shipping_fee(subtotal, is_remote):
    if subtotal >= 500000:
        fee = 0
    elif is_remote:
        fee = 50000
    else:
        fee = 30000
    return fee
~~~

Các đường đi:

| Test | subtotal | is_remote | Đường đi | Expected fee |
| --- | ---: | --- | --- | ---: |
| SH-01 | 600.000 | False | Nhánh miễn phí | 0 |
| SH-02 | 400.000 | True | Chưa đạt ngưỡng, khu vực xa | 50.000 |
| SH-03 | 400.000 | False | Chưa đạt ngưỡng, khu vực thường | 30.000 |

Ba test trên thực thi cả ba nhánh trong hàm. Cần bổ sung giá trị biên 499.999, 500.000 và 500.001 nếu mục tiêu còn bao gồm xác minh chính xác điều kiện ngưỡng.

### 5.3. Bao phủ nhánh có bảo đảm mọi câu lệnh được chạy không?

Trong mã có thể đo thông thường, bao phủ mọi nhánh thường kéo theo nhiều câu lệnh trên các nhánh đó được chạy. Tuy nhiên, cách công cụ định nghĩa và loại trừ mã có thể ảnh hưởng kết quả. Quan trọng hơn, branch coverage không tự bảo đảm mọi tổ hợp điều kiện bên trong một quyết định phức hợp đã được thử.

## 6. Bao phủ điều kiện (condition coverage)

Một quyết định có thể gồm nhiều điều kiện Boolean nhỏ. Bao phủ điều kiện kiểm tra mỗi điều kiện nguyên tử đã nhận cả giá trị True và False ít nhất một lần hay chưa.

Ví dụ:

~~~python
def approve_refund(is_paid, within_window):
    if is_paid and within_window:
        approve()
    else:
        reject()
~~~

Quyết định gồm hai điều kiện:

- A: is_paid
- B: within_window

Một bộ test có thể gồm:

| Test | A: đã thanh toán | B: trong thời hạn | Kết quả quyết định |
| --- | --- | --- | --- |
| RF-01 | True | True | True |
| RF-02 | False | True | False |

Hai test này bao phủ cả hai kết quả của quyết định: True và False. A đã có True và False, nhưng B chỉ có True. Vì vậy:

- Branch/decision coverage đạt 100% với hai nhánh của if.
- Condition coverage chưa đạt 100% vì điều kiện B chưa từng False.

Để bao phủ condition, thêm:

| Test | A | B | Kết quả quyết định |
| --- | --- | --- | --- |
| RF-03 | True | False | False |

Lúc này A và B đều đã nhận True và False.

### 6.1. Vì sao condition coverage khác branch coverage?

Branch coverage quan tâm kết quả cuối của biểu thức quyết định. Condition coverage quan tâm từng điều kiện nhỏ cấu thành biểu thức.

Với biểu thức A and B, chỉ cần một điều kiện False thì quyết định đã False. Nếu chỉ kiểm tra một lần A=False, B=True và một lần A=True, B=True, cả hai nhánh đã được đi qua nhưng chưa biết điều kiện B có ảnh hưởng độc lập hay không.

Condition coverage giúp phát hiện điều kiện bị bỏ quên trong thiết kế test, nhưng bản thân nó cũng không chứng minh mỗi điều kiện đã độc lập làm thay đổi quyết định.

## 7. Bao phủ kết hợp quyết định và điều kiện (MC/DC)

**Modified Condition/Decision Coverage (MC/DC)** là tiêu chí bao phủ mạnh hơn, thường dùng trong những lĩnh vực có yêu cầu bảo đảm nghiêm ngặt. Mục tiêu là chứng minh mỗi điều kiện nguyên tử có thể độc lập làm thay đổi kết quả của quyết định, trong khi các điều kiện khác được giữ phù hợp.

Với A and B, có thể dùng ba tổ hợp:

| Test | A | B | Decision | Chứng minh |
| --- | --- | --- | --- | --- |
| MC-01 | True | True | True | Kết quả cơ sở |
| MC-02 | False | True | False | Thay A làm decision đổi, giữ B=True |
| MC-03 | True | False | False | Thay B làm decision đổi, giữ A=True |

Từ đó:

- A độc lập làm thay đổi quyết định qua MC-01 và MC-02.
- B độc lập làm thay đổi quyết định qua MC-01 và MC-03.
- Decision có cả True và False.

MC/DC không chỉ đếm việc mỗi điều kiện đã từng True và False. Nó cần các cặp test cho thấy từng điều kiện có ảnh hưởng độc lập tới quyết định. Với biểu thức phức tạp hơn, cần phân tích logic, điều kiện bị che khuất (masking), ràng buộc dữ liệu và quy tắc áp dụng của tiêu chuẩn/ngành.

MC/DC thường được nhắc tới trong phần mềm có yêu cầu an toàn cao. Không nên áp dụng hình thức hoặc tuyên bố đạt MC/DC chỉ dựa trên tỷ lệ condition coverage nếu chưa chứng minh tính độc lập của từng điều kiện.

## 8. Bao phủ đường đi (path coverage)

Bao phủ đường đi xem xét các đường đi có thể qua luồng điều khiển. Một test thực thi một đường đi cụ thể; nhiều test có thể cần thiết để bao phủ các đường đi khác nhau.

### 8.1. Ví dụ hai quyết định tuần tự

~~~python
def calculate_discount(is_member, has_coupon):
    discount = 0
    if is_member:
        discount += 10000
    if has_coupon:
        discount += 20000
    return discount
~~~

Có bốn đường đi:

| Test | is_member | has_coupon | Expected discount |
| --- | --- | --- | ---: |
| PD-01 | True | True | 30.000 |
| PD-02 | True | False | 10.000 |
| PD-03 | False | True | 20.000 |
| PD-04 | False | False | 0 |

Nếu chỉ chạy PD-01 và PD-04, mỗi quyết định đều có True và False ở cấp bộ test, nhưng hai tổ hợp còn lại chưa được thực thi. Bộ test có thể đạt branch coverage 100% mà chưa đạt path coverage cho bốn đường đi này.

### 8.2. Vì sao path coverage khó đạt đầy đủ?

- Số đường đi tăng theo số quyết định và tổ hợp nhánh.
- Vòng lặp có thể tạo vô số đường đi do số lần lặp không giới hạn.
- Đệ quy có thể tạo độ sâu thực thi khác nhau.
- Một số đường kết hợp không thể xảy ra vì ràng buộc logic.
- Lỗi có thể phụ thuộc dữ liệu, thời gian, trạng thái hoặc lịch thực thi ngoài CFG.

Do đó, 100% path coverage thường không thực tế với chương trình có vòng lặp hoặc nhiều điều kiện. Nhóm thường giới hạn số vòng lặp, chọn đường đi quan trọng hoặc sử dụng tiêu chí đường đi độc lập.

### 8.3. Đường đi khả thi và không khả thi

Đường đi khả thi có ít nhất một bộ đầu vào thỏa mọi điều kiện trên đường đó. Đường đi không khả thi không thể được thực thi với bất kỳ đầu vào hợp lệ nào.

Nếu công cụ báo một nhánh không bao phủ, hãy kiểm tra:

1. Có đầu vào nào thỏa điều kiện để đi tới nhánh không?
2. Nhánh có bị điều kiện trước đó loại trừ không?
3. Môi trường hoặc test harness có thể tạo trạng thái cần thiết không?
4. Đó là logic chết, điều kiện mâu thuẫn hay giới hạn instrumentation?

Không nên tạo test giả hoặc sửa điều kiện sản phẩm chỉ để đạt tỷ lệ bao phủ. Cần ghi rõ lý do nếu một phần mã không thể thực thi hoặc không thuộc phạm vi.

## 9. Độ phức tạp chu trình và đường đi độc lập

Độ phức tạp chu trình (cyclomatic complexity) ước lượng số đường đi độc lập tuyến tính trong đồ thị luồng điều khiển. Chỉ số này có thể hỗ trợ xác định số trường hợp cần xem xét để bao phủ các cấu trúc độc lập.

Công thức tổng quát:

\[
M = E - N + 2P
\]

Trong đó:

- E: số cạnh của đồ thị.
- N: số nút của đồ thị.
- P: số thành phần liên thông (với một hàm/đồ thị đơn thường là 1).

Với một đồ thị có một điểm vào và một điểm ra, công thức thường rút gọn thành M = E - N + 2. Với mã có cấu trúc điều khiển thông thường, có thể ước lượng bằng số điểm quyết định cộng 1.

### 9.1. Ví dụ

Hàm shipping_fee có hai điểm quyết định:

1. subtotal >= 500000
2. is_remote (chỉ được đánh giá khi quyết định đầu là False)

Cyclomatic complexity theo cấu trúc này là 2 + 1 = 3. Có ba đường đi độc lập:

- Đạt ngưỡng miễn phí.
- Chưa đạt ngưỡng và khu vực xa.
- Chưa đạt ngưỡng và khu vực thường.

Ba test SH-01, SH-02 và SH-03 có thể bao phủ các đường đi độc lập này.

### 9.2. Chỉ số này nói gì và không nói gì?

Cyclomatic complexity:

- Giúp ước lượng mức phân nhánh và độ phức tạp luồng điều khiển.
- Hỗ trợ ưu tiên review và thiết kế test cho hàm có nhiều quyết định.
- Có thể gợi ý mã cần được tách nhỏ hoặc đơn giản hóa.

Nhưng nó không:

- Cho biết test có assertion đúng hay không.
- Đo trực tiếp độ khó hiểu của toàn bộ thiết kế.
- Chứng minh mọi tổ hợp dữ liệu hoặc trạng thái đã được kiểm tra.
- Cho biết có bao nhiêu defect trong hàm.
- Bảo đảm mọi đường đi là khả thi.

Đây là chỉ số cấu trúc, không phải thước đo chất lượng độc lập.

## 10. Thiết kế test từ cấu trúc mã

Một quy trình thực tế:

1. **Xác định mục tiêu và test basis:** quy tắc nào cần xác minh, mã hoặc thành phần nào triển khai quy tắc đó?
2. **Đọc cấu trúc điều khiển:** tìm if, else, switch, vòng lặp, xử lý exception, điều kiện kết hợp và các điểm return.
3. **Vẽ hoặc đọc CFG:** xác định nút quyết định, nhánh và đường đi quan trọng.
4. **Liên hệ điều kiện với dữ liệu:** chọn đầu vào làm điều kiện True/False, đi qua từng nhánh và tạo trạng thái cần thiết.
5. **Xác định expected result độc lập:** dùng yêu cầu, quy tắc, phép tính hoặc bất biến.
6. **Viết test và assertion:** kiểm tra kết quả có ý nghĩa, không chỉ thực thi mã.
7. **Chạy và xem báo cáo coverage:** xác định câu lệnh/nhánh còn thiếu.
8. **Phân tích phần chưa bao phủ:** bổ sung test, làm rõ đường không khả thi hoặc xem lại mã chết.
9. **Đánh giá rủi ro còn lại:** ghi phần chưa kiểm tra và lý do.

### 10.1. Ví dụ thiết kế theo nhánh

Mã:

~~~python
def can_place_order(customer_active, stock, quantity):
    if not customer_active:
        return "CUSTOMER_INACTIVE"
    if quantity < 1 or quantity > 5:
        return "INVALID_QUANTITY"
    if stock < quantity:
        return "OUT_OF_STOCK"
    return "ACCEPTED"
~~~

Các test đề xuất:

| Test | customer_active | stock | quantity | Đường đi mong đợi | Expected result |
| --- | --- | ---: | ---: | --- | --- |
| OR-01 | False | 5 | 2 | Nhánh khách không hoạt động | CUSTOMER_INACTIVE |
| OR-02 | True | 5 | 0 | Nhánh số lượng không hợp lệ | INVALID_QUANTITY |
| OR-03 | True | 5 | 6 | Nhánh số lượng vượt tối đa | INVALID_QUANTITY |
| OR-04 | True | 2 | 3 | Nhánh hết hàng | OUT_OF_STOCK |
| OR-05 | True | 5 | 2 | Nhánh chấp nhận | ACCEPTED |

Test OR-02 và OR-03 đều đi vào cùng nhánh điều kiện quantity < 1 or quantity > 5, nhưng giúp xác minh hai phía của miền giá trị. Nếu mục tiêu chỉ là branch coverage, một test đại diện có thể đủ để thực thi nhánh từ chối; nếu mục tiêu là kiểm tra logic biên, cần cả hai.

Thứ tự điều kiện có ý nghĩa: OR-01 không đi tới các quyết định sau vì hàm return sớm. Nếu chỉ dùng customer_active=False, các nhánh quantity và stock vẫn chưa được thực thi.

### 10.2. Thiết kế test cho điều kiện phức hợp

Với điều kiện quantity >= 1 and quantity <= 5, cần kiểm tra:

- Quantity=1 và quantity=5 để xác minh biên hợp lệ.
- Quantity=0 để điều kiện thứ nhất False.
- Quantity=6 để điều kiện thứ hai False.
- Giá trị bên trong như 3 để kiểm tra trường hợp thông thường.

Nếu cần MC/DC, thiết kế cặp dữ liệu sao cho mỗi điều kiện có thể độc lập làm đổi kết quả quyết định trong khi điều kiện còn lại được giữ phù hợp. Không nhầm số lượng giá trị biên với bằng chứng MC/DC; hai kỹ thuật có mục tiêu khác nhau.

## 11. Diễn giải báo cáo code coverage

Một công cụ coverage có thể báo:

| Chỉ số | Kết quả minh họa |
| --- | ---: |
| Statement coverage | 92% |
| Branch coverage | 78% |
| Condition coverage | 70% |
| Function coverage | 95% |

Các chỉ số này có mẫu số khác nhau. Không cộng hoặc lấy trung bình tùy tiện để tạo một “điểm coverage tổng”. Hãy đọc:

- Chỉ số đang đo đơn vị nào?
- Mã sinh tự động, mã thư viện hoặc mã không thuộc phạm vi có bị tính không?
- Các nhánh chưa chạy nằm ở phần nào và có rủi ro gì?
- Có đường không khả thi hoặc mã không còn được sử dụng không?
- Test có assertion đủ mạnh để phát hiện kết quả sai không?
- Bộ test đã chạy trên đúng phiên bản và cấu hình chưa?

### 11.1. Coverage tăng không đồng nghĩa test tốt hơn

Giả sử một test gọi hàm và chạy qua mọi câu lệnh nhưng không kiểm tra kết quả. Coverage tăng, nhưng test có thể không phát hiện bất kỳ lỗi tính toán nào.

Một test có assertion mạnh trên một nhánh quan trọng đôi khi có giá trị hơn nhiều test chỉ thực thi mã mà không kiểm tra hành vi.

Để đánh giá chất lượng test, cần xem thêm:

- Chất lượng expected result và assertion.
- Khả năng phát hiện defect đã biết hoặc lỗi được cấy có kiểm soát (mutation testing).
- Mức bao phủ yêu cầu và rủi ro.
- Tính ổn định, khả năng tái lập và thời gian phản hồi.
- Phần mã chưa được kiểm tra và lý do.

### 11.2. Line coverage và statement coverage

Một dòng mã có thể chứa nhiều câu lệnh, hoặc một câu lệnh có thể trải trên nhiều dòng. Vì vậy, line coverage và statement coverage không nhất thiết giống nhau. Cần xem công cụ đo dòng, câu lệnh hay block để hiểu báo cáo.

Ví dụ:

~~~python
if urgent: send_alert(); record_audit()
~~~

Một dòng có thể chứa hai câu lệnh. Công cụ đo line coverage có thể đánh dấu dòng đã chạy khi một phần dòng được thực thi, trong khi statement coverage có thể phân biệt từng câu lệnh. Cách đo cụ thể phụ thuộc ngôn ngữ và công cụ.

## 12. Giới hạn và rủi ro khi theo đuổi coverage

### 12.1. Mã đã chạy không đồng nghĩa đã kiểm thử đúng

Coverage cho biết một phần cấu trúc đã được thực thi. Nó không chứng minh:

- Kết quả được so sánh với oracle đúng.
- Assertion có khả năng phát hiện sai lệch.
- Đầu vào đại diện cho dữ liệu thực tế.
- Các yêu cầu phi chức năng đã được kiểm tra.
- Tích hợp bên ngoài hoạt động đúng.
- Mã không có defect.

### 12.2. Coverage cao có thể che giấu test yếu

Một test có thể gọi hàm, không kiểm tra kết quả và vẫn làm mọi dòng mã được chạy. Nếu nhóm đặt mục tiêu phần trăm mà không xem chất lượng assertion, người viết test có thể tối ưu để chạy mã thay vì xác minh hành vi.

### 12.3. Mã không thể bao phủ

Các nguyên nhân thường gặp:

- Nhánh không khả thi do điều kiện mâu thuẫn.
- Mã chết hoặc không còn được gọi.
- Xử lý lỗi chỉ xảy ra trong môi trường đặc biệt.
- Khó tạo trạng thái hoặc phụ thuộc bên ngoài.
- Giới hạn của instrumentation hoặc công cụ.

Nhóm cần phân loại và ghi lý do. Không nên loại mã khỏi mẫu số chỉ để nâng phần trăm nếu chưa có căn cứ và quy trình phê duyệt.

### 12.4. Đừng tối ưu một con số duy nhất

Coverage là công cụ định hướng. Mục tiêu thực tế là giảm rủi ro và có bằng chứng đáng tin cậy. Một nhánh tính tiền hoặc phân quyền chưa được kiểm tra có thể đáng quan tâm hơn nhiều dòng mã tiện ích chưa bao phủ.

## 13. Kết hợp structural coverage với các kỹ thuật thiết kế khác

| Kỹ thuật | Góc nhìn | Cách kết hợp |
| --- | --- | --- |
| Phân hoạch tương đương | Nhóm dữ liệu có cách xử lý tương tự | Chọn dữ liệu trong từng nhóm để đi qua nhánh tương ứng. |
| Giá trị biên | Giá trị tại và quanh giới hạn | Dùng để kích hoạt các điều kiện so sánh nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn và lớn hơn hoặc bằng. |
| Bảng quyết định | Tổ hợp quy tắc nghiệp vụ | Đối chiếu các tổ hợp nghiệp vụ với nhánh trong mã. |
| Chuyển trạng thái | Hành vi theo trạng thái trước/sau | Tạo dữ liệu để thực thi các nhánh chuyển trạng thái hợp lệ và bị từ chối. |
| Kiểm thử dựa trên rủi ro | Mức độ tác động và khả năng xảy ra | Ưu tiên nhánh quan trọng, lỗi và đường đi hiếm nhưng nguy hiểm. |
| Mutation testing | Khả năng test phát hiện thay đổi sai có chủ đích | Đánh giá assertion có phát hiện logic bị đảo hoặc thay đổi hay không. |

Một test suite mạnh thường kết hợp nhiều góc nhìn. Ví dụ, branch coverage có thể cho biết nhánh hết hàng chưa chạy; phân hoạch dữ liệu giúp chọn SKU hết hàng; bảng quyết định kiểm tra kết hợp trạng thái khách và tồn kho; assertion xác minh không có đơn được tạo.

## 14. Checklist thiết kế test theo cấu trúc

### Trước khi viết test

- [ ] Đã xác định chức năng và quy tắc cần xác minh.
- [ ] Đã đọc cấu trúc điều khiển liên quan.
- [ ] Đã xác định các câu lệnh, quyết định, điều kiện và nhánh.
- [ ] Đã xác định đường đi quan trọng và ràng buộc dữ liệu.
- [ ] Đã có oracle/expected result độc lập.

### Khi chọn dữ liệu và viết test

- [ ] Có dữ liệu kích hoạt từng nhánh cần thiết.
- [ ] Có giá trị biên cho các điều kiện so sánh.
- [ ] Điều kiện phức hợp được xem xét ở mức condition hoặc MC/DC khi cần.
- [ ] Tiền điều kiện và trạng thái ban đầu được xác minh.
- [ ] Assertion kiểm tra hành vi và kết quả có ý nghĩa.
- [ ] Các đường đi không khả thi được nhận diện và giải thích.

### Khi đọc báo cáo

- [ ] Biết công cụ đo statement, line, branch, condition hay path.
- [ ] Đã xem phần mã chưa được bao phủ, không chỉ nhìn phần trăm.
- [ ] Đã phân tích mã chết, nhánh không khả thi và giới hạn instrumentation.
- [ ] Coverage được liên kết với đúng build và bộ test.
- [ ] Rủi ro còn lại được ghi nhận; không dùng coverage làm kết luận chất lượng duy nhất.

## 15. Bài tập thực hành

### Bài tập 1 — Phân biệt statement và branch coverage

Cho mã:

~~~python
def send_reminder(is_overdue):
    if is_overdue:
        send_notification()
    write_audit_log()
    return True
~~~

Chỉ chạy test is_overdue=True. Những câu lệnh nào đã chạy? Nhánh nào chưa chạy? Statement và branch coverage có thể là bao nhiêu?

**Gợi ý tự đối chiếu:** Các câu lệnh send_notification, write_audit_log và return True đều chạy; statement coverage có thể là 100%. Nhánh False chưa chạy, nên branch coverage là 1/2 = 50% theo mô hình hai kết quả của quyết định.

### Bài tập 2 — Condition coverage

Cho điều kiện is_paid and within_window. Hai test là (True, True) và (False, True). Decision coverage và condition coverage đạt mức nào?

**Gợi ý tự đối chiếu:** Decision có True và False nên branch/decision coverage là 100%. Điều kiện is_paid có cả hai giá trị, nhưng within_window chỉ True; condition coverage chưa đạt 100%. Thêm (True, False) sẽ bao phủ B=False.

### Bài tập 3 — Thiết kế MC/DC

Với quyết định A and B, hãy chọn bộ test tối thiểu minh họa mỗi điều kiện độc lập làm thay đổi quyết định.

**Gợi ý tự đối chiếu:** Dùng (A=True, B=True) cho decision True; (A=False, B=True) chứng minh A độc lập; (A=True, B=False) chứng minh B độc lập. Mỗi cặp chỉ đổi một điều kiện và giữ điều kiện còn lại ở True.

### Bài tập 4 — Đường đi và tổ hợp

Một hàm có hai quyết định tuần tự, mỗi quyết định có hai nhánh độc lập. Có bao nhiêu tổ hợp đường đi trong mô hình đơn giản? Hãy liệt kê các test data Boolean.

**Gợi ý tự đối chiếu:** Có 2^2 = 4 tổ hợp: (True, True), (True, False), (False, True), (False, False). Nếu có điều kiện ràng buộc hoặc return sớm, cần kiểm tra tổ hợp nào thực sự khả thi.

### Bài tập 5 — Đánh giá coverage thực tế

Pipeline báo statement coverage 98%, branch coverage 72%. Nhóm có nên kết luận chất lượng đạt 98% không? Hãy nêu các bước tiếp theo.

**Gợi ý tự đối chiếu:** Không. Cần xem nhánh chưa bao phủ thuộc logic nào, ưu tiên theo rủi ro, xác minh có nhánh lỗi/biên quan trọng chưa chạy, xem assertion và oracle, kiểm tra mã chết/nhánh không khả thi và bổ sung test có mục tiêu. Báo cáo nên nêu cả hai chỉ số và rủi ro còn lại.

## Ghi nhớ để áp dụng

Bao phủ câu lệnh cho biết mã nào đã chạy; bao phủ nhánh cho biết các kết quả quyết định nào đã được thực thi; bao phủ điều kiện xem từng điều kiện Boolean; MC/DC kiểm tra ảnh hưởng độc lập của từng điều kiện; bao phủ đường đi xem xét chuỗi nhánh và luồng thực thi.

Hãy dùng cấu trúc mã để tìm khoảng trống và chọn dữ liệu có chủ đích, nhưng luôn đối chiếu với yêu cầu và oracle. Phần trăm coverage là bằng chứng về mức thực thi cấu trúc trong một phạm vi, không phải chứng nhận phần mềm không còn lỗi. Kết hợp coverage với assertion mạnh, kiểm thử theo rủi ro và các kỹ thuật thiết kế khác sẽ tạo bộ test hữu ích hơn.
