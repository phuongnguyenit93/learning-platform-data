# Giữ tổng phân bổ khớp tổng khoản thu và xử lý phần lẻ

> **Trọng tâm bài học:** Giữ từng đồng của khoản thu trong đúng nguồn, đích và trạng thái khi phân bổ, xử lý phần dư rồi hủy hoặc trả từng phần. **Nguyên tắc cốt lõi:** Hai tổng bằng nhau chưa đủ; kế hoạch phải bảo toàn cả hàng, cột và quyền tiền theo cùng phiên, không đổi chủ một đồng vì sắp xếp màn hình hay gửi lại yêu cầu.

## Mục tiêu học tập

- Phân biệt nghĩa vụ đã chấp nhận, khoản thu thật, tiền đang đáp ứng đơn và tiền quyết toán sau phí.
- Tính phần nguyên, phần dư và ma trận nhiều nguồn theo đúng nhu cầu còn thiếu cùng thứ tự đã chốt.
- Đối chiếu đẳng thức từng nguồn với tổng từng đích và các phần tiền chưa gán, phải trả, đang hoàn hoặc đã hoàn.
- Thiết kế kết quả ổn định khi đổi thứ tự hiển thị, gửi lại, xử lý đồng thời hoặc khôi phục sau gián đoạn.
- Viết tiêu chí nghiệm thu cho hủy một đơn vị, hoàn nhiều nguồn chưa rõ và sản phẩm cuối mà không nhân tiền hoặc quyền hàng.

## 1. Tổng đúng ở đầu đơn chưa đủ để bảo vệ từng dòng

Một đơn có hai nguồn trả tiền, ba dòng hàng và một khoản phí giao. Tổng khách đã trả khớp tổng đơn, nhưng khi cộng các ô phân bổ lại thiếu một đồng. Nhân viên thêm đồng đó vào dòng đang đứng cuối màn hình. Sau khi khách đổi cách sắp xếp, dòng nhận phần lẻ thay đổi. Khách trả một món ở hai thời điểm khác nhau có thể nhận hai số tiền khác nhau dù không có chính sách nào thay đổi.

Một lỗi khác nghiêm trọng hơn: đơn đã được đáp ứng đủ bằng nguồn A, nguồn B đến muộn vẫn bị chia hết vào các dòng. Bảng phân bổ có tổng bằng tổng thu, nhưng mỗi dòng đang được trả hai lần. Nếu nhóm vận hành coi tiền phân bổ là quyền giao, hệ thống có thể sinh thêm lệnh kho. Nếu chỉ xóa nguồn B để bảng khớp giá đơn, cửa hàng lại làm mất dấu tiền thật của khách.

Bài này tập trung vào **bảo toàn tiền trong phân bổ khoản thu** và xử lý phần lẻ bằng quy tắc có thể lặp lại. Phân bổ giảm giá được dùng để xác định nghĩa vụ từng dòng trước đó; nó không thay thế bước phân bổ nguồn tiền và không phải một khoản thu.

Một kết quả tốt phải đồng thời giải thích được:

- Mỗi khoản thu thật đã đi vào những phần nào của đơn, còn bao nhiêu chưa gán hoặc phải trả lại.
- Mỗi dòng và khoản phí được đáp ứng bao nhiêu, còn thiếu bao nhiêu, không bị đáp ứng vượt nghĩa vụ hiện hành.
- Một đồng phần dư thuộc dòng hoặc phần lượng nào theo quy tắc đã chốt, không theo thứ tự hiển thị.
- Khi hủy hoặc trả một đơn vị, tiền được chuyển thành quyền hoàn từ đúng nguồn, không làm mất lịch sử thu.
- Khi cùng yêu cầu được gửi lại, không có thêm tiền phân bổ, thêm khoản hoàn hoặc thêm quyền lấy sản phẩm cuối.

Không thể đạt những điều này bằng một ô “đã trả đủ” hoặc bằng cách so hai tổng cuối cùng rồi điều chỉnh thủ công cho bằng nhau.

## 2. Chốt đúng phạm vi trước khi đặt đẳng thức

### 2.1. Bốn tổng thường bị gọi chung là tổng thanh toán

| Tổng cần gọi đúng tên | Nó trả lời điều gì? | Không được dùng thay cho |
|---|---|---|
| Nghĩa vụ đã chấp nhận | Khách phải đáp ứng bao nhiêu cho hàng, phí và các thành phần của đúng phiên đơn? | Số tiền nguồn đã thực sự thu |
| Tổng thu thật đã xác minh | Có bao nhiêu khoản thu riêng, giá trị và tiền tệ nào? | Số tiền còn được giữ sau hủy hoặc trả |
| Tiền đã phân bổ đáp ứng phần đơn | Phần nào của các nguồn đang bảo đảm cho phần nghĩa vụ còn hợp lệ? | Toàn bộ tiền đang nằm ở cửa hàng |
| Tiền quyết toán về người bán | Nhà cung cấp chuyển về bao nhiêu sau phí hoặc các bút toán riêng? | Số khách đã trả theo nghĩa vụ |

Ví dụ một khoản thu gốc được xác minh là 300.000 đồng nhưng nguồn chuyển ròng 296.400 vì phí người bán 3.600. Trong giả định phí thuộc người bán, khách đã trả 300.000. Không sửa khoản thu xuống 296.400 rồi tạo công nợ 3.600 cho khách. Phí là một đối tượng đối chiếu khác.

Tương tự, nguồn chỉ xác nhận giữ hạn mức 300.000 chưa phải bằng chứng đã thu 300.000. Mô hình bài này chỉ đưa **khoản thu thành công đủ căn cứ** vào tổng thu. Các lệnh đang chờ, chưa rõ hoặc quyền thu chưa sử dụng được theo dõi riêng để ngăn thu lại không an toàn.

### 2.2. Các giới hạn của mô hình trong bài

Mỗi bảng tiền của bài dùng một tiền tệ và một đơn vị nhỏ nhất đã xác định. Các ví dụ chính dùng VND với đơn vị tính là một đồng, không có quy đổi tiền tệ, đảo thu hoặc tranh chấp. Số dư thanh toán là một nguồn đã được xác minh sử dụng thành công, không phải mã giảm giá.

Nếu có biến động đảo thu, tranh chấp hoặc quy đổi, phải bổ sung đúng loại bút toán và phạm vi tiền tệ. Không ép chúng vào một số âm không giải thích được chỉ để giữ công thức của ví dụ. Không cộng 100.000 VND và 10 USD thành “100.010 tiền đã thu”.

Các chính sách về hoàn, giữ phí, thứ tự nguồn và giao hàng trong bài là **giả định học tập của từng ca**, không phải quy định mặc định của mọi nhà cung cấp hoặc cửa hàng.

### 2.3. Dòng đích không nhất thiết chỉ là sản phẩm

Một nghĩa vụ có thể gồm dòng hàng, phí giao và phí dịch vụ đã được chấp nhận. Nếu tổng đơn có phí nhưng bảng phân bổ chỉ chứa hàng, tổng cột sẽ không bằng tổng đơn. Cần chọn một trong hai cách và nêu rõ:

1. Có ô đích riêng cho từng loại phí trong cùng bảng phân bổ.
2. Tách bảng hàng và bảng phí nhưng đối chiếu được tổng chung, không bỏ phí hoặc cộng phí hai lần.

Bài dùng cách thứ nhất. Phí giao là một đích riêng. Việc phân bổ một nguồn vào phí không tự quyết định phí được hoàn hay không; quyền hoàn phí vẫn theo chính sách của nhánh hủy/trả.

## 3. Ba lớp bảo toàn: theo nguồn, theo đích và theo trạng thái tiền

### 3.1. Ma trận nguồn – đích

Gọi:

- C_s là giá trị khoản thu thật của nguồn s, sau khi đã nhận diện và loại bản tin lặp.
- d_i là nghĩa vụ của đích i ở phiên đang được xét.
- a_si là số tiền từ nguồn s phân bổ đáp ứng đích i.
- r_i là phần nghĩa vụ đích i còn chưa được đáp ứng.

Trong một ảnh chụp phân bổ chưa có hủy hoặc hoàn:

- Tổng theo một cột i không vượt d_i.
- r_i = d_i − tổng các a_si của cột i, và r_i không âm.
- Tổng theo một nguồn không vượt C_s.
- Phần nguồn chưa dùng phải có tên và trạng thái, không biến mất vì chưa nằm trong ma trận.

Nếu đơn đã được đáp ứng đủ và không có tiền dư, tổng mỗi cột bằng d_i, tổng mỗi hàng bằng C_s, tổng toàn ma trận vừa bằng tổng nghĩa vụ vừa bằng tổng thu. Nếu chỉ thu một phần, tổng ma trận nhỏ hơn nghĩa vụ là kết quả đúng; không phát minh tiền để lấp cột.

Nếu thu thừa, không thể vừa giữ mọi cột không vượt nghĩa vụ vừa ép toàn bộ thu vào ma trận đáp ứng đơn. Phần thừa phải đi vào hồ sơ ngoài nghĩa vụ bán, như quyền phải trả lại đã được xác minh hoặc tiền chưa đủ căn cứ gán.

### 3.2. Đẳng thức theo từng khoản thu

Để theo dõi sau hủy hoặc hoàn, bài dùng các ô tiền **không chồng lặp** cho mỗi nguồn:

| Ký hiệu | Ý nghĩa tại ảnh chụp hiện hành |
|---|---|
| C_s | Khoản thu thật lịch sử, không bị xóa khi hoàn |
| A_s | Phần của nguồn đang đáp ứng giá trị cửa hàng được giữ cho phần đơn hợp lệ |
| U_s | Phần chưa đủ căn cứ gán vào nghĩa vụ hoặc quyền trả lại |
| E_s | Quyền phải trả lại đã xác định, chưa dành cho một lần hoàn còn hiệu lực |
| B_s | Phần đã dành cho lần hoàn đang thực hiện hoặc còn chưa rõ kết quả |
| F_s | Tiền đã được xác nhận hoàn thành công từ nguồn đó |

Trong phạm vi của mô hình:

**C_s = A_s + U_s + E_s + B_s + F_s.**

Tất cả các thành phần là số nguyên không âm theo đơn vị tiền đã chọn. B_s là một phần quyền trả lại đã được dành, không phải quyền hoàn mới cộng thêm vào E_s. F_s là kết quả đã xảy ra, không phải giá trị lệnh vừa gửi.

Bảng này là **phân loại hiện hành của một khoản thu**, không phải chỉ dẫn sửa lịch sử. Nhật ký vẫn giữ việc một phần từng được phân bổ vào dòng rồi chuyển sang hoàn vì hủy. Không cộng ma trận phân bổ lịch sử với bảng hiện hành như hai lượng tiền độc lập.

### 3.3. Vì sao cần kiểm cả ba lớp?

Kiểm tổng toàn đơn có thể bỏ sót việc nguồn A bị phân quá 10.000 trong khi nguồn B còn thừa 10.000. Kiểm theo nguồn có thể vẫn bỏ sót hai nguồn cùng đáp ứng một dòng. Kiểm cả hàng và cột vẫn chưa giải thích được một khoản hoàn đang chờ bị cộng vào số đã hoàn.

Vì vậy, một bộ kiểm tra tối thiểu cần:

- Đúng nguồn và đúng tiền tệ.
- Đúng tổng hàng, tổng cột và phần còn lại.
- Đúng phiên nghĩa vụ, phần lượng và trạng thái hiện hành.
- Đúng chuyển loại giữa E_s, B_s và F_s.
- Không có hiệu lực bổ sung từ yêu cầu hoặc thông báo lặp.

### 3.4. Luồng kiểm chứng một kế hoạch bảo toàn

```mermaid
flowchart TD
    A["Nhận bằng chứng khoản thu và yêu cầu phân bổ"] --> B{"Đủ căn cứ danh tính, số tiền và đơn vị?"}
    B -->|Chưa| C["Giữ hồ sơ xác minh; không tạo số tiền cho vừa tổng"]
    B -->|Đủ| D["Hợp nhất cùng khoản; đọc phần nguồn còn được phép dùng"]
    D --> E["Đọc phiên nghĩa vụ, đích đủ điều kiện và nhu cầu còn thiếu"]
    E --> F{"Tổng nhu cầu S có dương?"}
    F -->|Không| G["Phân loại tiền chưa gán hoặc quyền trả lại theo căn cứ"]
    F -->|Có| H["Chọn P trong giới hạn; tính phần nguyên và số dư nguyên"]
    H --> I["Cấp đúng phần dư theo thứ tự ổn định đã chốt"]
    I --> J{"Tổng nguồn, cột và giới hạn từng ô đều khớp?"}
    J -->|Không| C
    J -->|Có| K["Công bố một kế hoạch có hiệu lực và lưu phân bổ gốc"]
    K --> L{"Có hủy hoặc trả hợp lệ của đúng phần lượng?"}
    L -->|Có| M["Chuyển đúng phần nguồn qua E, B và F theo bằng chứng"]
    L -->|Chưa| N["Đối chiếu trạng thái hiện hành và quyền hàng riêng"]
    M --> N
    G --> N
    N --> O["Giữ kết quả cho bản gửi lại; theo dõi phần chưa kết thúc"]
```

K phải được chốt trên nhu cầu và phần nguồn còn hiệu lực, không chỉ một ảnh chụp đọc lúc bắt đầu. Ở M, hoàn đang chờ chưa phải F: phải bảo vệ phần B và tra cùng lần thực hiện; còn N không cấp quyền giao chỉ từ việc phép cộng đã khớp. Luồng mô tả hợp đồng kết quả nghiệp vụ, không thay cho bằng chứng xử lý cạnh tranh của nhóm thiết kế.

## 4. Chốt chính sách phân bổ trước khi xử lý phần lẻ

Một phép chia chỉ đúng khi mẫu số và số cần chia đúng. Trước khi tính, cần chốt các quyết định sau.

| Quyết định | Ví dụ của chính sách được chọn | Hệ quả nếu bỏ trống |
|---|---|---|
| Phạm vi đích | Hàng sau giảm và phí giao riêng | Một đội chia cả phí, đội khác không |
| Cơ sở trọng số | Nghĩa vụ còn thiếu của từng đích | Dòng đã đủ vẫn nhận tiền mới |
| Số được phép phân bổ | Không vượt tiền thật còn khả dụng và tổng nhu cầu đủ điều kiện | Thu thừa bị nhồi vào dòng |
| Thứ tự nguồn | Nguồn số dư trước, thẻ sau trong một kế hoạch đã chốt | Cùng tổng nhưng nguồn hoàn của một món thay đổi |
| Đơn vị tiền | Một đồng cho ca VND | Phát sinh số lẻ không thực hiện được |
| Quy tắc phần dư | Phần lẻ lớn trước; hòa thì mã đích ổn định | Thứ tự giao diện quyết định quyền tiền |
| Thời điểm đóng băng | Khi kế hoạch được chấp nhận và có hiệu lực | Tải lại làm phân bổ lại nguồn đã dùng |
| Điều chỉnh sau chốt | Ghi phiên và quan hệ chuyển loại, giữ lịch sử | Không giải thích được tiền cũ đi đâu |

Không có một thứ tự nguồn duy nhất phù hợp mọi mô hình. Có thể phân bổ theo nguồn có ràng buộc riêng, theo kế hoạch khách đã chọn hoặc theo một quy tắc đã công bố. Điều quan trọng là không chọn lại tùy tiện khi đã biết phương án nào làm thao tác hoàn thuận tiện hơn.

Nếu khoản thu thứ hai được phép đáp ứng phần còn thiếu, cần đọc **nhu cầu còn lại sau phân bổ có hiệu lực**, không dùng tổng nghĩa vụ ban đầu lần nữa. Nếu một nguồn chỉ được dùng cho nhóm hàng nhất định, tổng cơ sở của nguồn đó chỉ gồm đích đủ điều kiện; phần không dùng được phải được xử lý đúng bản chất.

## 5. Chia bằng số nguyên và phân phối phần dư có căn cứ

### 5.1. Đầu vào của một lượt chia

Giả sử cần phân bổ một số nguyên P cho các đích đủ điều kiện có nhu cầu còn thiếu d_i không âm. Chọn:

- S là tổng d_i.
- P không lớn hơn S và không lớn hơn tiền thật còn được phép dùng của nguồn.
- Đích có d_i bằng 0 không nhận phần dư.

Nếu S bằng 0, không chia. Nếu nguồn còn tiền, chuyển sang quyết định tiền chưa gán hoặc tiền thừa theo bằng chứng. Không chia cho 0, không gán hết vào một dòng đã đủ và không tự thêm một khoản phí để chứa phần còn lại.

### 5.2. Phần nguyên, phần dư và thứ tự ổn định

Với mỗi đích:

1. Tính tử số n_i = P × d_i.
2. Chia n_i cho S để có phần nguyên q_i và số dư nguyên t_i.
3. Tính R = P − tổng q_i.
4. Cấp thêm một đơn vị tiền cho R đích có t_i lớn nhất.
5. Nếu t_i bằng nhau, dùng mã đích ổn định của cùng phiên theo quy tắc đã chốt.

Kết quả a_i bằng q_i hoặc q_i cộng 1. Do đã cấp đúng R đơn vị, tổng a_i bằng P.

Không cần dùng các chữ số thập phân gần đúng để so phần lẻ: khi cùng mẫu số S, so t_i là đủ. Trong đặc tả, cần yêu cầu phép tính bảo toàn được các số nguyên đầu vào và kết quả, không làm tròn giá trị trung gian theo số chữ số hiển thị. Việc chọn kiểu số và giới hạn thực hiện do nhóm kỹ thuật chứng minh; BA phải đưa dữ liệu kiểm tra sát giới hạn mà hệ thống nhận.

### 5.3. Ví dụ phần dư nhỏ nhưng quyền tiền phải cố định

Ba đích có nhu cầu lần lượt 101, 100 và 99 đồng; cần phân bổ 100 đồng. Đây là bộ số nhỏ để thử quy tắc, không phải giá bán tham chiếu.

| Đích | d_i | n_i = 100 × d_i | q_i | t_i với S = 300 | Phần cấp thêm | a_i |
|---|---:|---:|---:|---:|---:|---:|
| A | 101 | 10.100 | 33 | 200 | 1 | 34 |
| B | 100 | 10.000 | 33 | 100 | 0 | 33 |
| C | 99 | 9.900 | 33 | 0 | 0 | 33 |
| Tổng | 300 | 30.000 | 99 | Không cộng dư khác ý nghĩa | 1 | **100** |

Nhu cầu còn lại là A 67, B 67, C 66, tổng 200. Khoản thu tiếp theo 200 chỉ đáp ứng đúng các phần còn lại ấy. Không chia 200 theo lại tỷ trọng 101:100:99 rồi vá sai lệch để cố đủ từng cột.

Nếu ba nhu cầu đều bằng 100 và chỉ phân bổ 100, các phần lẻ hòa nhau. Mã A được ưu tiên ổn định thì kết quả là A 34, B 33, C 33. Đổi thứ tự trình bày C–B–A không làm A mất đồng phần dư.

### 5.4. Trần từng đích và ràng buộc khác

Với cách chia theo nhu cầu còn thiếu, P không vượt S và mỗi d_i đã là giới hạn của đích. Phải kiểm kết quả không vượt giới hạn này.

Nếu doanh nghiệp dùng một cơ sở trọng số khác với trần được phép nhận, công thức ở trên chưa đủ. Ví dụ một nguồn chỉ được dùng tối đa 20.000 cho phí hoặc một đích đã được dành bởi kế hoạch khác. Khi đó phải xác định dung lượng còn thực sự dùng được và quy tắc phân phối lại phần bị chặn. Không được cắt phần vượt rồi để tiền mất, cũng không tự dồn sang đích khác ngoài chính sách.

## 6. Nhiều nguồn: tổng hàng đúng, tổng cột đúng và kết quả có thể giải thích

### 6.1. Phân bổ từng nguồn theo một kế hoạch có hiệu lực

Có hai lựa chọn thường gặp, cần phân biệt thay vì trộn ngầm:

- **Giữ phân bổ từng lượt đã có hiệu lực:** nguồn sau đáp ứng phần còn thiếu. Thứ tự có hiệu lực là một phần lịch sử và có thể ảnh hưởng nguồn của từng dòng.
- **Lập một kế hoạch chung trước khi chốt:** dùng danh sách nguồn đã xác minh, thứ tự logic và phiên nhu cầu cố định rồi công bố một ma trận nhất quán.

Ca chính dùng lựa chọn thứ hai với thứ tự logic số dư trước, thẻ sau. Thứ tự nguồn trong kế hoạch không nhất thiết là thứ tự thông báo đến. Nếu còn thiếu bằng chứng một nguồn bắt buộc, kế hoạch chưa được gọi là hoàn tất.

Không được vừa công bố phân bổ nguồn A đã chốt vừa âm thầm tính lại toàn ma trận khi nguồn B xuất hiện, trừ khi có một thay đổi hợp lệ với lịch sử và ràng buộc bảo vệ các quyền đã phát sinh.

### 6.2. Chia theo lô và chia từng lần có thể khác một đồng

Làm tròn một lần trên tổng hai khoản không luôn tạo cùng các ô với việc chia riêng từng khoản. Đây không tự là lỗi số học; có thể là hai chính sách khác nhau.

Ví dụ bộ kiểm thử có nhu cầu A 2 đồng, B 1 đồng và hai nguồn riêng, mỗi nguồn 1 đồng. Chia nguồn thứ nhất theo nhu cầu 2:1 thì A nhận 1. Nhu cầu còn lại thành 1:1; chia nguồn thứ hai và hòa ưu tiên mã A thì A nhận thêm 1. Kết quả hai lượt là A 2, B 0, dù mỗi lượt đều đọc đúng nhu cầu còn lại. Nếu chia chung 2 đồng theo cơ sở ban đầu 2:1, phần nguyên là A 1, B 0 và đồng dư thuộc B; kết quả chung là A 1, B 1. Hai cách cùng bảo toàn tổng 2 nhưng khác đích, chưa kể việc gán lại cho từng nguồn.

Đặc tả phải chốt đơn vị của một lượt làm tròn, thứ tự nguồn và nguyên tắc chia lại. Không hứa đồng thời “mỗi khoản riêng đều theo phần dư của chính nó” và “gộp/tách khoản tùy ý luôn cho đúng cùng mọi ô” khi chưa chứng minh được.

### 6.3. Không lấy số khoản thu làm số lần mua

Hai khoản thu thật có thể cùng đáp ứng một đơn. Mỗi khoản cần danh tính riêng, nhưng đơn và nhu cầu hàng không tăng.

Một khoản thu có thể xuất hiện qua nhiều thông báo và tra cứu. Nhật ký bằng chứng tăng, C_s không tăng. Hai khoản riêng cùng số tiền lại phải được ghi đủ, sau đó xác định phần thừa nếu tổng vượt nghĩa vụ. Chống lặp ở cấp mã đơn sẽ che mất khoản thật; chống lặp chỉ bằng mã thông báo có thể cộng cùng khoản hai lần.

## 7. Bộ dữ kiện xuyên suốt: đơn 570.000 và hai nguồn thu

### 7.1. Ảnh chụp giá đã được chấp nhận

Cửa hàng Mộc có đơn MOC-PB-006:

| Đích | Nội dung | Trước giảm | Giảm đã phân bổ | Nghĩa vụ ròng |
|---|---|---:|---:|---:|
| L10 | 2 khăn, 150.000/khăn | 300.000 | 30.000 | 270.000 |
| L20 | 1 bình | 200.000 | 20.000 | 180.000 |
| L30 | 1 túi | 100.000 | 10.000 | 90.000 |
| F10 | Phí giao toàn đơn | 30.000 | 0 | 30.000 |
| Tổng | Hàng và phí | 630.000 | 60.000 | **570.000** |

Giảm 60.000 đã được xác định hợp lệ và phân bổ theo chính sách của ca. Mỗi khăn có giá ròng 135.000. Không dùng khoản giảm như một nguồn đã trả thêm 60.000.

Nguồn W-006 là số dư thanh toán đã sử dụng thành công 100.000. Nguồn C-006 là khoản thu thẻ thành công 470.000. Không có nguồn tiền, hoàn tiền, phí thanh toán hoặc điều chỉnh nào khác trong chuỗi chính.

### 7.2. Chính sách phân bổ của ca

- Lập kế hoạch sau khi đã xác minh đủ hai nguồn và đúng phiên đơn.
- Đích đủ điều kiện gồm L10, L20, L30 và F10.
- Chia W-006 trước theo tỷ trọng nghĩa vụ ròng còn thiếu.
- C-006 đáp ứng phần còn lại, không tính lại tỷ trọng trên tổng gốc.
- Làm tròn theo phương pháp phần dư mục 5; hòa dùng mã đích tăng dần.
- Khi hủy một khăn sau chốt, giữ giá của phần còn lại và không xét lại ngưỡng giảm.
- Phí giao không hoàn nếu vẫn giao phần còn lại; hủy toàn bộ trước giao có chính sách riêng nêu ở từng nhánh.
- Cho phép hoàn đúng nguồn số dư và nguồn thẻ trong giới hạn đã xác minh. Đây là khả năng giả định của ca.
- Có thể giao phần còn hợp lệ khi đã tách đủ tiền phải trả khách và phần A đáp ứng đủ giá trị giữ lại; không bắt buộc mọi lần hoàn đã thành công trước bàn giao.

Quyền hàng đã được giữ hợp lệ cho 2 khăn, 1 bình cuối và 1 túi. Giá và ma trận tiền không tự tạo thêm hàng. Chỉ bàn giao phần còn quyền hiện hành theo chính sách trả trước của ca.

### 7.3. Tính W-006 bằng phần nguyên và số dư

Ở lượt W, P = 100.000 và S = 570.000:

| Đích | Phần chính xác, chỉ để diễn giải | q_i | t_i | a_Wi sau cấp dư |
|---|---:|---:|---:|---:|
| L10 | 47.368 + 240.000/570.000 | 47.368 | 240.000 | 47.368 |
| L20 | 31.578 + 540.000/570.000 | 31.578 | 540.000 | 31.579 |
| L30 | 15.789 + 270.000/570.000 | 15.789 | 270.000 | 15.790 |
| F10 | 5.263 + 90.000/570.000 | 5.263 | 90.000 | 5.263 |
| Tổng | 100.000 | **99.998** | Không phải một tổng tiền | **100.000** |

Còn R = 2 đồng. L20 nhận một đồng vì số dư lớn nhất, L30 nhận một đồng tiếp theo. Không chọn L10 chỉ vì nó là dòng đầu hoặc F10 vì dễ gọi là “điều chỉnh phí”.

### 7.4. Ma trận đã chốt và kiểm hai chiều

| Nguồn | L10 | L20 | L30 | F10 | Tổng theo nguồn |
|---|---:|---:|---:|---:|---:|
| W-006 | 47.368 | 31.579 | 15.790 | 5.263 | **100.000** |
| C-006 | 222.632 | 148.421 | 74.210 | 24.737 | **470.000** |
| Tổng đích | **270.000** | **180.000** | **90.000** | **30.000** | **570.000** |

C-006 đúng bằng nhu cầu còn lại từng đích. W không còn U, E, B hoặc F; C cũng vậy. Mỗi nguồn có C_s = A_s. Tổng nguồn 570.000 và tổng đích 570.000.

Phân bổ L10 xuống hai phần đơn vị ổn định U1 và U2:

| Phần khăn | Giá ròng | W-006 | C-006 |
|---|---:|---:|---:|
| L10/U1 | 135.000 | 23.684 | 111.316 |
| L10/U2 | 135.000 | 23.684 | 111.316 |
| Tổng L10 | 270.000 | 47.368 | 222.632 |

U1 và U2 là phần lượng nghiệp vụ trong ảnh chụp, không bắt buộc là số sê-ri vật lý. Chúng giúp chỉ ra một phần đã hủy không được dùng lại cho yêu cầu hủy khác.

## 8. Ví dụ hoàn chỉnh: một đồng không được đổi nguồn hoàn sau khi chốt

### 8.1. Chuỗi chính

Khách hủy đúng L10/U2 trước bàn giao, được chấp nhận. Các món còn lại vẫn giao theo giá đã chốt.

| Mốc | Sự kiện có bằng chứng | Kết quả tiền | Kết quả hàng/quyền |
|---|---|---|---|
| M1 | Chấp nhận phiên đơn 570.000 và giữ đủ hàng | Chưa suy đã thu chỉ từ bảng giá | Một nhu cầu 2 khăn, 1 bình, 1 túi |
| M2 | W-006 và C-006 được xác minh thành công | Ghi đúng 100.000 và 470.000, không đếm số thông báo | Chưa cấp thêm giữ chỗ từ khoản thu |
| M3 | Kế hoạch phân bổ được chốt | Ma trận mục 7.4 có hiệu lực | Chỉ xét quyền thực hiện theo hiện trạng |
| M4 | Chấp nhận hủy L10/U2 | Quyền nhận lại 135.000, gồm W 23.684 và C 111.316 | Hủy đúng một khăn; kết thúc quyền giao và nhả đúng phần giữ còn hiệu lực |
| M5 | Dành và gửi hai phần hoàn cùng quyền hủy | W: B = 23.684; C: B = 111.316; F cả hai còn 0 | Khăn U1, bình và túi không tự bị hủy |
| M6 | Hoàn thẻ thành công, hoàn số dư còn chưa rõ | C: F = 111.316, B = 0; W vẫn B = 23.684 | Không làm mất quyền nhận lại từ W |
| M7 | Kiểm quyền hiện hành và giao phần còn lại | A_W = 76.316, A_C = 358.684, tổng bảo đảm 435.000 | Giao 1 khăn, 1 bình, 1 túi; không giao khăn hủy |
| M8 | Hoàn W được xác nhận thành công | F_W = 23.684, F_C = 111.316; hoàn tổng 135.000 | Không dùng kết quả hoàn để giữ thêm hàng |
| M9 | Tin thu, tin hoàn và yêu cầu hủy cũ tới lại | Mọi tổng và nguồn cũ giữ nguyên | Không hủy khăn U1, không giao hoặc nhả bình lần nữa |

Ở M4, giá trị cửa hàng được giữ là 135.000 + 180.000 + 90.000 + 30.000 = **435.000**. Không hoàn 150.000 theo giá niêm yết, không tính lại giảm toàn đơn và không chuyển giảm của khăn hủy sang bình.

### 8.2. Kiểm đẳng thức theo từng nguồn tại M6

| Nguồn | C_s | A_s | U_s | E_s | B_s | F_s | Kiểm tổng bên phải |
|---|---:|---:|---:|---:|---:|---:|---:|
| W-006 | 100.000 | 76.316 | 0 | 0 | 23.684 | 0 | 100.000 |
| C-006 | 470.000 | 358.684 | 0 | 0 | 0 | 111.316 | 470.000 |
| Tổng | 570.000 | 435.000 | 0 | 0 | 23.684 | 111.316 | **570.000** |

Thu ròng thực tế lúc này là 570.000 − 111.316 = 458.684. Trong đó chỉ 435.000 thuộc giá trị phần giữ; 23.684 vẫn phải trả khách. Không dùng 458.684 làm A để chứng minh khách được giao thêm hàng.

Sau M8, tổng F là 135.000, B bằng 0, A vẫn 435.000. Thu ròng cuối 435.000 khớp phần hàng và phí được giữ hợp lệ.

### 8.3. Vì sao giữ các quyết định này?

1. **Dùng số nguyên và quy tắc dư trước khi chốt:** W có đủ tổng 100.000 mà không phát sinh ô thập phân không thực hiện được.
2. **Giữ nguồn theo phần lượng:** quyền của khăn U2 có đúng 23.684 từ W và 111.316 từ C. Việc thẻ hoàn nhanh hơn không cho phép hoàn thay cả 135.000 từ thẻ.
3. **Chuyển loại thay vì xóa lịch sử:** tại M4 một phần A chuyển sang E; tại M5 chuyển E sang B; khi thành công chuyển B sang F. C_s vẫn nguyên.
4. **Giữ giá và quyền hàng độc lập:** ma trận đúng không cho phép giao khăn hủy hoặc giành bình cuối của người mua khác.
5. **Theo dõi kết thúc từng nguồn:** hoàn thẻ xong không đồng nghĩa toàn bộ quyền hủy đã được giải quyết. W chưa rõ vẫn có người theo dõi.

### 8.4. Hai nhánh thay thế không cộng vào chuỗi chính

**Nhánh thu thêm thật:** nếu sau M3 xuất hiện khoản C-006-B độc lập 570.000 cho cùng nghĩa vụ, không thêm ma trận đáp ứng thứ hai. Khi chưa có thay đổi hàng, 570.000 đã được đáp ứng đủ; khoản mới phải được ghi đầy đủ và xử lý phần không phục vụ nghĩa vụ. Nếu bằng chứng cho phép kết luận toàn khoản mới là tiền thừa phải trả, nguồn mới có E = 570.000, A = 0. Không chỉ xóa khoản thu.

**Nhánh đơn đã hủy toàn bộ trước khi biết tiền:** giả sử quyết định hủy hợp lệ đã dừng toàn đơn, quyền bình cuối đã cấp cho người mua khác; chính sách của nhánh hoàn toàn bộ gồm phí. Khi W và C được xác minh, A của đơn cũ bằng 0, quyền trả lại tổng 570.000 theo hai nguồn. Không áp dụng thêm quyền hoàn riêng U2 135.000 của nhánh đã chốt và chỉ hủy một khăn. Tiền đúng tổng không hồi sinh quyền bình.

## 9. Điều chỉnh sau chốt, hủy từng phần và tiền còn chưa rõ

### 9.1. Không sửa ma trận cũ như chưa từng tồn tại

Cần giữ quan hệ từ:

- Phiên nghĩa vụ và kế hoạch nguồn ban đầu.
- Phần lượng được hủy hoặc trả.
- Quyền trả lại được chấp nhận.
- Phần tiền chuyển loại của từng nguồn.
- Mỗi lần thực hiện hoàn cùng kết quả.

Nếu nhu cầu giảm 135.000, không âm thầm chia lại toàn bộ W/C trên phần hàng còn lại theo tỷ trọng mới. Làm như vậy có thể đổi nguồn của quyền hoàn đã phát hành, trong khi một lệnh hoàn cũ vẫn có khả năng thành công.

Một thay đổi nguồn nếu thật sự được phép cần quyết định riêng, điều kiện nhà cung cấp, lịch sử và kiểm soát những lần thực hiện đang mở. Nó không phải sửa lỗi phần lẻ thông thường.

### 9.2. Hủy nhiều lần không tiêu thụ cùng phần lượng hai lần

Nếu dòng có ba đơn vị với giá ròng không chia hết, cần phân bổ ổn định đến đơn vị hoặc dùng cơ chế lũy kế tương đương có thể truy ngược. Tổng các phần đã xử lý không vượt giá ròng dòng; xử lý hết phải khớp toàn dòng theo chính sách.

Cùng mã yêu cầu và cùng nội dung phải trả kết quả hiện có, không lấy tiếp đơn vị chưa hủy. Cùng mã nhưng số lượng khác phải được nhận diện là xung đột nội dung, không ghi đè quyết định cũ.

### 9.3. Kết quả hoàn chưa rõ không làm phần tiền trở lại khả dụng

Ở M6, W có B = 23.684. Không được đưa 23.684 lại vào A chỉ vì quá thời gian chờ. Nguồn có thể đã hoàn nhưng cửa hàng chưa biết. Cũng không chuyển B về E rồi tạo một lần hoàn độc lập ngoài liên kết hồ sơ cũ.

Chỉ kết luận phù hợp về lần thực hiện mới cho phép giải phóng phần dành và đánh giá thử lại cùng nghĩa vụ. Nếu thất bại có kết luận, quyền khách vẫn còn; trạng thái thực hiện thay đổi không tự xóa E hoặc quyền cần giải quyết.

## 10. Phiên, gửi lại và cạnh tranh có thể làm đúng phép chia nhưng sai tiền

### 10.1. Hai luồng cùng dùng phần chưa phân bổ

Nguồn có 100.000 chưa gán. Hai luồng cùng đọc số đó rồi mỗi luồng phân 100.000 cho một nhóm đích khác nhau. Từng phép chia có thể bảo toàn tổng riêng, nhưng tổng hiệu lực là 200.000 trên một nguồn.

Yêu cầu nghiệp vụ phải là chỉ một kết quả có hiệu lực trên cùng phần tiền và cùng phiên, hoặc một kết quả hợp nhất được chứng minh không vượt giới hạn. Chỉ kiểm tra số dư ở đầu luồng không đủ; cần kiểm kết quả cuối khi hai tác động cạnh tranh.

### 10.2. Hai nguồn cùng nhìn một nhu cầu còn thiếu

Dòng còn thiếu 100.000. Hai nguồn thật cùng đến và mỗi nguồn đều phân đủ 100.000 cho dòng. Tổng hàng theo nguồn đúng, cột sai. Phải chốt phân bổ theo nhu cầu hiện hành và chuyển phần không cần vào trạng thái phù hợp, không phát thêm hàng để dùng hết tiền.

### 10.3. Thu cạnh tranh hủy hoặc hết hạn

Một kế hoạch đọc đơn còn hiệu lực, nhưng hủy đã chốt trước điểm công bố phân bổ. Phân bổ cũ không được dùng để mở giao phần đã hủy. Phải đánh giá hiệu lực trên đúng phiên và ghi tiền thật theo quyền hiện hành.

Ngược lại, tác vụ hết hạn dùng ảnh chụp cũ không được nhả quyền đã được chuyển hợp lệ sang thực hiện. Cần kiểm cả tiền lẫn quyền của sản phẩm cuối: không vừa giao cho đơn cũ vừa cấp cùng hàng cho đơn mới.

### 10.4. Khôi phục sau gián đoạn chỉ tiếp tục phần còn thiếu

Nếu đã ghi khoản thu nhưng chưa công bố kế hoạch, lần chạy lại không được ghi tiền lần hai. Nếu kế hoạch có hiệu lực nhưng thiếu cập nhật màn hình, chỉ khôi phục phần hiển thị hoặc tác động còn thiếu.

Không dùng quy tắc “gặp trùng thì kết thúc ngay” cho mọi trường hợp: có thể tiền không tăng nhưng quyền hợp lệ vẫn bị bỏ dở. Cần phân biệt tác động đã hoàn tất với việc cần tiếp tục dưới cùng danh tính.

## 11. Hồ sơ bàn giao và tiêu chí nghiệm thu

### 11.1. Một bản ghi phân bổ phải giải thích được điều gì?

| Nhóm dữ kiện | Tối thiểu cần chỉ ra |
|---|---|
| Phạm vi tiền | Khoản thu, tài khoản/kênh, tiền tệ, đơn vị nhỏ nhất và giá trị đã xác minh |
| Phạm vi nghĩa vụ | Đơn, phiên giá, các dòng/phần lượng, phí và nhu cầu còn thiếu |
| Chính sách chia | Đích đủ điều kiện, trọng số, thứ tự nguồn, trần, quy tắc phần dư và hòa |
| Kết quả | Ma trận nguyên, tổng hàng/cột, phần còn lại, trạng thái U/E/B/F theo nguồn |
| Hiệu lực | Danh tính yêu cầu, nội dung đã nhận, phiên kế hoạch và quan hệ thay thế nếu có |
| Điều chỉnh | Quyết định hủy/trả, nguồn hoàn, phần đã dành, kết quả từng lần thực hiện |
| Quyền hàng | Giữ, chuyển, giao, hủy và dấu vết phần lượng để tiền không tự nhân hàng |

Không cần đưa dữ liệu thẻ nhạy cảm vào hồ sơ học tập hoặc tiêu chí. Một mã tham chiếu có quyền tra cứu phù hợp đủ để nối chứng cứ tiền; dữ liệu thừa không giúp chứng minh bảo toàn.

### 11.2. Mười tám tiêu chí trọng tâm

| Mã | Cho trước – Khi | Kết quả phải kiểm được |
|---|---|---|
| AC01 | Đơn có hàng và phí; lập ma trận | Tổng đích bao gồm đủ thành phần theo phạm vi, phí không bị bỏ hoặc tính hai lần |
| AC02 | Nguồn chỉ giữ hạn mức hoặc còn chưa rõ; lập kế hoạch tiền đã thu | Không cộng vào C_s thành công; giữ đường theo dõi và chặn thu lại không an toàn |
| AC03 | Khoản thu gốc 300.000, quyết toán ròng 296.400 vì phí người bán | C_s vẫn 300.000; không tạo nợ khách 3.600 chỉ từ phí |
| AC04 | P = 100, d = 101/100/99; chia theo quy tắc bài | Kết quả 34/33/33, tổng 100; nhu cầu còn 67/67/66 |
| AC05 | Các số dư hòa, giao diện đổi thứ tự | Đích nhận phần dư giữ theo mã ổn định, không đổi theo vị trí hiển thị |
| AC06 | Không có nhu cầu đích đủ điều kiện | Không chia cho 0; nguồn còn lại có trạng thái U hoặc E theo bằng chứng |
| AC07 | Thu một phần nhỏ hơn nghĩa vụ | Tổng cột không vượt nghĩa vụ; phần thiếu còn rõ, không tự cho giao một món chỉ vì món ấy có một phần tiền |
| AC08 | Tổng thu lớn hơn tổng nhu cầu hợp lệ | Chỉ phần cần được đưa vào A; phần còn lại không biến mất hoặc bị nhồi vào dòng |
| AC09 | W/C của MOC-PB-006 cùng được chốt | Hàng W 100.000, C 470.000; các cột 270.000/180.000/90.000/30.000 |
| AC10 | Cùng khoản thu được báo bằng nhiều mã thông báo | C_s và tổng phân bổ không tăng; bằng chứng có thể được bổ sung |
| AC11 | Hai khoản thật khác danh tính cùng số tiền | Ghi đủ hai khoản; xử lý thừa theo nghĩa vụ, không loại khoản sau chỉ vì cùng mã đơn |
| AC12 | Hai tác động cùng dùng phần chưa gán của nguồn | Tổng hiệu lực không vượt phần nguồn có thật, không chỉ từng luồng tự báo kiểm tra đạt |
| AC13 | Hai nguồn đồng thời đáp ứng cùng phần thiếu | Tổng cột không vượt nhu cầu; có một kế hoạch nguồn nhất quán |
| AC14 | Hủy U2 của MOC-PB-006 sau chốt | Quyền 135.000 gồm W 23.684 và C 111.316; không chia lại nguồn theo tỷ trọng mới |
| AC15 | Hoàn C xong, W còn chưa rõ | F_C 111.316, B_W 23.684, A tổng 435.000; không báo hoàn đủ hoặc dùng B để cấp thêm quyền |
| AC16 | Cùng yêu cầu hủy gửi lại hoặc cùng mã đổi nội dung | Bản tương đương không tiêu thụ U1; nội dung khác không ghi đè quyết định U2 |
| AC17 | Hủy/hết hạn đã thắng và sản phẩm cuối thuộc khách khác; tiền được biết muộn | Ghi tiền và quyền xử lý, không phục hồi giữ/giao từ riêng bằng chứng thu |
| AC18 | Gián đoạn sau ghi tiền hoặc sau chốt kế hoạch; chạy lại | Tiếp tục đúng phần thiếu, không ghi lại tiền, chia lại phần dư hoặc phát thêm hàng/hoàn |

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong đơn hàng | Cách sửa cần thể hiện trong đặc tả |
|---|---|---|
| Chỉ so tổng thu với tổng đơn | Hàng/cột sai bù trừ cho nhau mà không bị phát hiện | Kiểm theo từng nguồn, từng đích và tổng chung |
| Dùng số tiền chuyển ròng làm khách đã trả | Khách bị đòi phí thuộc người bán | Tách khoản thu gốc, phí và quyết toán |
| Cộng giữ hạn mức hoặc lệnh chờ vào C_s | Cho giao khi chưa đạt chính sách tiền | Chốt ánh xạ bằng chứng được tính là đã thu |
| Làm tròn độc lập từng ô | Tổng ma trận thiếu hoặc thừa một vài đồng | Tính phần nguyên rồi cấp đúng phần dư có quy tắc |
| Cấp phần dư cho dòng đầu/cuối giao diện | Tải lại hoặc sắp xếp làm thay quyền hoàn | Dùng mã ổn định và lưu chính sách hòa |
| Chia lại mỗi lần mở trang đơn | Nguồn của cùng món đổi dù không có quyết định mới | Đọc kế hoạch đã chốt, không phát hành lại |
| Nguồn sau dùng lại nhu cầu gốc | Dòng nhận vượt nghĩa vụ và có thể mở giao sai | Dùng nhu cầu còn thiếu theo phân bổ có hiệu lực |
| Ép tiền thừa vào phí giao | Tạo nghĩa vụ khách chưa từng đồng ý | Tách tiền thừa hoặc tiền chưa gán đúng bản chất |
| Chống trùng theo mỗi mã đơn | Mất dấu khoản thu thật thứ hai | Nhận diện khoản thu và liên kết nghĩa vụ riêng |
| Chống trùng chỉ bằng mã thông báo | Một khoản được cộng nhiều lần qua nhiều kênh | Hợp nhất bằng danh tính sự thật tiền |
| Hai luồng cùng đọc số dư rồi tự chốt | Một đồng nguồn bảo đảm hai nghĩa vụ | Nghiệm thu kết quả cạnh tranh tại điểm hiệu lực |
| Hủy xong chia lại toàn bộ ma trận | Đổi nguồn hoàn đang có khả năng thực hiện | Ghi chuyển loại theo phần lượng và giữ lịch sử |
| Đếm E và B cùng một phần | Nghĩa vụ bị tăng giả, hạn mức hoàn sai | Chuyển loại không chồng lặp; B là phần đã dành |
| Gửi hoàn là ghi F ngay | Đóng hồ sơ khi khách chưa nhận tiền, dễ hoàn lại | Chỉ tăng F từ kết quả thành công phù hợp |
| Dùng giá trung bình đã làm tròn cho mọi đơn vị | Trả hết không khớp giá dòng | Phân bổ đơn vị hoặc cơ chế lũy kế có danh tính |
| Tiền được phân bổ là có quyền lấy hàng | Giao hàng đã hủy hoặc giành sản phẩm cuối | Kiểm quyền hiện hành độc lập với cửa tiền |

## 13. Bài thực hành

Mỗi bài dưới đây là một hồ sơ riêng. Không cộng khoản thu, giá hoặc khoản hoàn của bài trước vào bài sau. Làm bảng trước khi mở phần tự đối chiếu.

### Bài 1. Khoản thứ hai chỉ đáp ứng phần còn thiếu

Đơn BT-601 có ba đích hàng A 500.000, B 300.000 và C 200.000; không có phí hoặc ưu đãi khác. Tổng nghĩa vụ 1.000.000 VND. Hai khoản thu đã xác minh X 250.001 và Y 749.999. Chính sách: X chia trước theo nhu cầu còn thiếu, phần dư lớn trước và hòa ưu tiên A–B–C; Y đáp ứng phần còn lại. Chưa có hủy hoặc hoàn.

Nộp ma trận hai nguồn; tính phần nguyên và phần dư của X; chứng minh từng hàng/cột khớp. Nêu vì sao không được chia Y theo lại tỷ trọng gốc rồi tùy ý sửa một ô.

<details>
<summary>Tự đối chiếu Bài 1</summary>

X chia theo trọng số 5:3:2:

- A: 125.000,5, lấy phần nguyên 125.000.
- B: 75.000,3, lấy 75.000.
- C: 50.000,2, lấy 50.000.

Tổng phần nguyên 250.000, còn 1 đồng cấp cho A. X có A 125.001, B 75.000, C 50.000; tổng 250.001.

Y dùng nhu cầu còn lại: A 374.999, B 225.000, C 150.000; tổng 749.999. Cột A 500.000, B 300.000, C 200.000, tổng 1.000.000.

Nếu Y lại chia theo tỷ trọng gốc, các kết quả làm tròn có thể chuyển một đồng sang cột đã đủ hoặc khiến cột khác thiếu. Quy tắc ca là đáp ứng phần còn lại, không phải mỗi nguồn độc lập luôn dùng mẫu số gốc. Không tự vá ô sau cùng mà không giải thích bằng nhu cầu và chính sách.

Riêng bộ số BT-601, chia Y theo trọng số gốc rồi cấp dư tình cờ cũng ra 374.999/225.000/150.000. Sự trùng này không chứng minh hai chính sách tương đương: phải đối chiếu nhu cầu còn lại và dùng thêm ca biên như BT-602 để phân biệt. Không đánh dấu một kết quả sai chỉ vì cách tính trung gian khác khi các điều kiện và đầu ra của chính ca vẫn khớp; điều cần nghiệm thu là hợp đồng được áp dụng nhất quán.

</details>

### Bài 2. Hai nguồn, phần dư hòa và thứ tự màn hình

Đơn BT-602 có nhu cầu A 167 đồng, B 167 đồng, C 166 đồng. Đây là bộ giá trị nhỏ để kiểm thử, tổng 500 đồng. Hai nguồn X 199 đồng và Y 301 đồng đã thu thành công. Chia X trước, theo phần dư; hòa ưu tiên mã A trước B trước C. Y bù phần còn thiếu. Sau đó người dùng đổi màn hình sang C–B–A và cùng yêu cầu lập phân bổ được gửi lại.

Nộp các phần nguyên/số dư của X, ma trận cuối, nhu cầu còn lại sau X và kết quả của bản gửi lại. Viết hai tiêu chí kiểm tra lỗi đổi đồng phần dư theo giao diện và lỗi phân bổ lại Y trên nhu cầu gốc.

<details>
<summary>Tự đối chiếu Bài 2</summary>

S = 500. Với X = 199:

| Đích | Tử số | Phần nguyên | Số dư |
|---|---:|---:|---:|
| A | 33.233 | 66 | 233 |
| B | 33.233 | 66 | 233 |
| C | 33.034 | 66 | 34 |

Tổng phần nguyên 198, dư 1. A thắng hòa theo mã nên X là A 67, B 66, C 66. Nhu cầu còn lại là A 100, B 101, C 100; Y đúng 301 được phân theo các giá trị đó.

Đổi thứ tự màn hình không đổi A thành 66 hoặc chuyển đồng dư sang C. Cùng yêu cầu trả đúng kế hoạch đã có, không thêm nguồn hoặc làm tròn lại.

Hai tiêu chí mẫu: (1) Sau khi X đã chốt 67/66/66, đổi trình bày C–B–A và gửi lại vẫn trả cùng ô theo mã nguồn/đích. (2) Khi Y tới, cột B cần 101 còn A/C cần 100; kết quả phải làm các cột đúng 167/167/166, không lấy Y chia lại theo tỷ trọng ban đầu rồi bỏ sai lệch.

</details>

### Bài 3. Thu thừa, phí nguồn và chuyển loại tiền

Đơn BT-603 có A 300.000, B 100.000 và phí F 20.000; tổng 420.000 VND. X đã thu 150.000, Y đã thu 300.000, hai khoản thật riêng. Chính sách: chia X trước theo nhu cầu, Y đáp ứng phần còn lại; phần Y vượt được xác minh là phải trả lại. Không có hủy hàng. Nguồn Y quyết toán ròng 296.400 vì phí người bán 3.600.

Sau chốt, một lần hoàn Y 20.000 được gửi và còn chưa rõ. Sau đó nguồn xác nhận đúng lần ấy hoàn thành. Chưa thực hiện 10.000 còn lại. Có thêm hai thông báo khác mã về cùng X.

Nộp ma trận đáp ứng đơn, phần thừa, bảng C/A/U/E/B/F cho Y tại ba mốc trước gửi hoàn, đang chờ, thành công. Giải thích số thu thật của khách và vì sao phí không được làm ma trận mất 3.600.

<details>
<summary>Tự đối chiếu Bài 3</summary>

X có các phần chính xác A 107.142 + 360.000/420.000; B 35.714 + 120.000/420.000; F 7.142 + 360.000/420.000. Tổng phần nguyên 149.998, còn 2 đồng cấp cho A và F. X phân 107.143/35.714/7.143.

Nhu cầu còn lại là A 192.857, B 64.286, F 12.857; tổng 270.000. Y phân đúng 270.000 vào các đích, còn 30.000 phải trả lại. Tổng đáp ứng 420.000, tổng thu thật 450.000.

| Mốc Y | C | A | U | E | B | F |
|---|---:|---:|---:|---:|---:|---:|
| Chưa gửi hoàn | 300.000 | 270.000 | 0 | 30.000 | 0 | 0 |
| Dành và gửi 20.000, chưa rõ | 300.000 | 270.000 | 0 | 10.000 | 20.000 | 0 |
| Xác nhận hoàn xong 20.000 | 300.000 | 270.000 | 0 | 10.000 | 0 | 20.000 |

Mọi hàng có tổng bên phải 300.000. Không giữ E = 30.000 đồng thời B = 20.000 cho cùng phần, vì sẽ tạo tổng 320.000.

Tổng khách thu thật vẫn 450.000; sau hoàn thành công 20.000, thu ròng là 430.000, trong đó 420.000 đáp ứng đơn và 10.000 vẫn phải trả. Tiền quyết toán Y 296.400 chỉ giải thích dòng chuyển cho người bán sau phí, không sửa C_Y = 300.000. Hai thông báo của cùng X không tăng C_X hoặc phân bổ.

</details>

### Bài 4. Một đồng ở cấp đơn vị và hai kết quả hoàn khác nhau

Đơn BT-604 chỉ có một dòng hai đơn vị hàng, tổng giá ròng đã chốt 199.999 VND; không có phí. Quy tắc phần lượng gốc cho U1 giá 100.000 và U2 giá 99.999. Hai nguồn đã thu A 99.999 và B 100.000. Chính sách: chia A theo giá trị U1/U2 bằng phần dư lớn trước; B đáp ứng phần còn lại. Mã phần lượng giữ ổn định.

Khách đã nhận đủ, sau đó được chấp nhận trả U2, không xét lại giá U1. Hai phần hoàn theo nguồn được gửi. Hoàn B thành công 50.000, hoàn A còn chưa rõ. Yêu cầu trả U2 và tin hoàn B được gửi lại.

Nộp bảng nguồn đến từng phần lượng, số cần hoàn từng nguồn, bảng C/A/U/E/B/F của mỗi nguồn ở thời điểm hiện tại. Nêu kết quả phải giữ khi gửi lại và vì sao giá đơn vị có phần lẻ không được làm khách mất một đồng.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Với nguồn A, S = 199.999, P = 99.999. Phần nguyên cho U1 và U2 đều là 49.999. Hai số dư lần lượt 149.999 và 50.000, nên còn 1 đồng cấp cho U1.

| Nguồn | U1 | U2 | Tổng |
|---|---:|---:|---:|
| A | 50.000 | 49.999 | 99.999 |
| B | 50.000 | 50.000 | 100.000 |
| Tổng | 100.000 | 99.999 | **199.999** |

Quyền trả U2 là 99.999 gồm A 49.999 và B 50.000, không phải lấy trung bình rồi hoàn 100.000 hoặc 99.998.

Tại thời điểm đề:

| Nguồn | C | A hiện hành cho U1 | U | E | B đang chờ | F đã xong |
|---|---:|---:|---:|---:|---:|---:|
| A | 99.999 | 50.000 | 0 | 0 | 49.999 | 0 |
| B | 100.000 | 50.000 | 0 | 0 | 0 | 50.000 |
| Tổng | 199.999 | 100.000 | 0 | 0 | 49.999 | 50.000 |

Thu ròng thực tế 149.999 gồm 100.000 giá trị khách giữ và 49.999 còn phải trả. Không báo hoàn đủ hoặc đưa 49.999 về tiền khả dụng cho U1. Khi A hoàn thành, F_A tăng 49.999 và B_A giảm về 0; thu ròng cuối 100.000.

Bản gửi lại không trả thêm U1, không tăng F_B và không sinh một lệnh hoàn A độc lập. Một đồng được gắn với phần lượng ngay từ ảnh chụp đã chốt, không được làm tròn lại mỗi lần trả để đổi quyền của U2.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao tổng ma trận bằng tổng khoản thu vẫn có thể sai khi một dòng đã được đáp ứng đủ hoặc một nguồn bị phân quá mức?
2. Vì sao phải chốt đơn vị của lượt làm tròn và thứ tự nguồn, thay vì hứa gộp hay tách khoản luôn cho cùng mọi ô?
3. E_s và B_s khác nhau thế nào trong mô hình không chồng lặp của bài, và khi nào được chuyển B_s sang F_s?
4. Khi không còn nhu cầu đích đủ điều kiện nhưng nguồn vẫn còn tiền, vì sao không được tự dồn phần dư vào phí giao?
5. Một bản gửi lại sau gián đoạn cần giữ nguyên những gì, và vì sao cả làm lại toàn bộ lẫn bỏ ngay vì trùng đều có thể sai?
6. Hoàn một nguồn đã thành công có chứng minh toàn bộ quyền hủy đã kết thúc hoặc món trả đã bán lại được không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Hai tổng chung có thể che sai lệch bù trừ: một nguồn bị phân quá trong khi nguồn khác chưa dùng, hoặc hai nguồn cùng đáp ứng vượt một đích. Phải kiểm từng hàng, từng cột, giới hạn nguồn/đích và phần tiền có trạng thái ngoài ma trận; một tổng đúng không thay thế các bất biến còn lại.
2. Mỗi lượt cấp phần dư phụ thuộc mẫu số và nhu cầu tại lượt đó. Chia từng khoản có thể làm thay đổi nhu cầu cho khoản sau, còn chia chung chỉ làm tròn một lần. Cần công bố một chính sách và kiểm ca phân biệt như A 2/B 1 với hai nguồn 1 đồng; không dùng một ca tình cờ giống nhau để hứa hai cách luôn tương đương.
3. E_s là phần quyền trả lại chưa dành cho lần hoàn còn hiệu lực; B_s là phần đã dành và còn đang xử lý hoặc chưa rõ. Chúng là hai ô loại trừ nhau trong đẳng thức, không cộng cùng một giá trị vào cả hai. Chỉ bằng chứng hoàn thành công của đúng lần thực hiện mới chuyển phần tương ứng từ B_s sang F_s; kết quả chưa rõ không giải phóng tiền về A_s.
4. Phí giao là một nghĩa vụ đã được chấp nhận, không phải ô chứa chênh lệch tùy ý. Khi S bằng 0, phần còn lại phải giữ thành U_s nếu chưa đủ căn cứ gán, hoặc E_s khi đã xác định nghĩa vụ trả; tự tăng phí sẽ đổi thỏa thuận và che khoản tiền khách còn được nhận lại.
5. Giữ danh tính khoản thu, nội dung yêu cầu, phiên chính sách, ma trận có hiệu lực và phần lượng đã xử lý. Làm lại có thể cộng tiền hoặc cấp phần dư lần hai; bỏ ngay có thể để bước công bố hay hiển thị hợp lệ bị bỏ dở. Cần tìm đúng tác động chưa hoàn tất và tiếp tục trên quyền hiện hành dưới cùng danh tính.
6. Không. Ở M6, thẻ đã hoàn 111.316 nhưng số dư còn B = 23.684 nên quyền 135.000 chưa giải quyết đủ. Kết quả tiền cũng không thay bằng chứng nhận hàng và chất lượng: hàng trả chỉ bán lại theo luồng kiểm nhận riêng, còn phần chưa hủy vẫn phải kiểm quyền trước giao.

</details>

## 15. Checklist nghiệm thu

- [ ] Xác định đúng khoản thu, phạm vi tài khoản/kênh, tiền tệ và đơn vị tiền; giữ nguyên giá trị nguồn đã xác minh.
- [ ] Tách tổng nghĩa vụ, thu thật, phân bổ đáp ứng và quyết toán; phí người bán không thành phần khách còn nợ.
- [ ] Liệt kê đầy đủ đích hàng và phí theo phạm vi, nhu cầu còn thiếu và giới hạn nhận của từng đích.
- [ ] Chốt P, S, thứ tự nguồn, cấp làm tròn và quy tắc hòa; không chia khi S bằng 0 hoặc dùng nguồn chưa thu làm tiền thật.
- [ ] Đối chiếu tổng từng hàng không vượt nguồn, từng cột không vượt nghĩa vụ và mọi phần còn lại có trạng thái giải thích được.
- [ ] Thử phần dư hòa, đổi thứ tự hiển thị và bản gửi lại; các ô đã chốt giữ nguyên theo mã đích/phần lượng ổn định.
- [ ] Thử nhiều lượt và chia chung bằng ca cho kết quả khác nhau; chỉ áp chính sách đã chọn, không vá một ô để giấu khác biệt.
- [ ] Kiểm C_s = A_s + U_s + E_s + B_s + F_s tại từng mốc; cùng phần tiền không xuất hiện ở hai ô loại trừ nhau.
- [ ] Hủy một đơn vị dùng đúng giá và nguồn gốc; không chia lại ma trận của phần giữ hoặc dùng lại phần lượng đã xử lý.
- [ ] Hoàn chưa rõ giữ B_s, tra cùng hồ sơ; chỉ kết quả phù hợp tăng F_s và thông tin khách không báo xong quá sớm.
- [ ] Thử hai nguồn cùng đáp ứng một nhu cầu và hai tác động cùng dùng một nguồn; kết quả có hiệu lực không vượt hàng hoặc cột.
- [ ] Thử thu thừa, tiền muộn sau hủy và sản phẩm cuối; ghi đủ tiền thật nhưng không nhân nghĩa vụ bán, giữ/giao hoặc quyền hoàn.

## 16. Chốt bản phân tích bằng những điều có thể đối chiếu

Bảo toàn tổng không phải thao tác thêm một dòng “chênh lệch làm tròn” sau khi các phép chia đã chạy. Nó bắt đầu từ việc gọi đúng khoản thu, nghĩa vụ, đích phân bổ, tiền tệ và đơn vị. Phần dư được xử lý ở một lượt chia xác định, bằng khóa ổn định, trước khi kế hoạch được dùng để giải thích quyền từng dòng.

Bản bàn giao nên cho người đọc tự trả lời được:

- Khoản thu này có thật bao nhiêu, thuộc nguồn nào và phần nào chưa được gán?
- Mỗi dòng đang được đáp ứng bởi nguồn nào, còn thiếu hay đã đủ?
- Vì sao đúng đích đó nhận đồng phần dư và vì sao tải lại không đổi kết quả?
- Hủy một đơn vị chuyển tiền từ trạng thái nào sang trạng thái nào, hoàn từ những nguồn nào?
- Quyền nào chưa kết thúc khi một lần hoàn còn chưa rõ?
- Vì sao tiền đủ không tự cấp thêm một sản phẩm cuối hoặc phục hồi một phần đã hủy?

Nếu không giải thích được từng đồng theo những câu hỏi này, việc hai tổng cuối cùng bằng nhau mới chỉ là một kiểm tra số học, chưa phải một đặc tả phân bổ có thể dùng an toàn cho đơn hàng và quyền lợi khách.


## 17. Tài liệu tham khảo

Các nguồn sau dùng đối chiếu ý nghĩa số tiền và vòng đời giao dịch. Quy tắc phần dư, thứ tự nguồn và ma trận A/U/E/B/F trong bài là hợp đồng nghiệp vụ của ca, không được coi là thuật toán mặc định do các nền tảng này bảo đảm.

1. [Stripe Documentation — Supported currencies](https://docs.stripe.com/currencies): Tra đơn vị nhỏ nhất trong trường số tiền và phân biệt tiền thu với tiền quyết toán; dùng để chốt phạm vi trước khi chia số nguyên, không đoán đơn vị từ số chữ số.
2. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, giới hạn tổng theo khoản gốc, đích hoàn và tình trạng hoàn chưa hoàn tất; dùng để kiểm nguồn cùng chuyển trạng thái B_s/F_s.
3. [Shopify GraphQL Admin — OrderTransaction](https://shopify.dev/docs/api/admin-graphql/latest/objects/OrderTransaction): Tra loại/trạng thái giao dịch, số tiền và tiền tệ, quan hệ giao dịch cha, phí và thông tin quyết toán; dùng để nhận diện một khoản thật thay vì một nhãn đầu đơn hoặc số bản tin.
