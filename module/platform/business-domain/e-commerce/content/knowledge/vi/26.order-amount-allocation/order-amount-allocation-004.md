# Theo dõi tiền thu từ điểm, số dư và phương thức trả tiền bên ngoài

> **Trọng tâm bài học:** Theo dõi riêng điểm, số dư và khoản thu ngoài từ lựa chọn nguồn đến phân bổ xuống từng đơn vị, rồi giải quyết đúng nguồn khi hủy hoặc trả một phần. **Nguyên tắc cốt lõi:** Giá trị tương đương giúp kiểm tổng nhưng không biến điểm thành tiền mặt; nguồn mới giữ, nguồn đã dùng và khoản đã hoàn phải có bằng chứng riêng, không được nhân đôi bởi yêu cầu gửi lại.

## Mục tiêu học tập

- Phân biệt điểm giảm giá với điểm là nguồn đáp ứng, cùng số dư có nguồn gốc và tiền thu ngoài đã xác minh.
- Lập ma trận nguồn tới từng đơn vị hàng và phí, giữ tổng, đơn vị nguồn cùng quy tắc phần dư ổn định.
- Tính quyền nhận lại tích lũy, phần đã khôi phục và hạn mức còn được thực hiện theo từng nguồn.
- Thiết kế cách tiếp tục hoặc bù trừ khi một nguồn chưa rõ, nguồn khác đã có hiệu lực hoặc đơn đã mất quyền hàng.
- Viết tiêu chí nghiệm thu cho hoàn từng phần, hai khoản thu thật, thu hộ và quyền của người mua sản phẩm cuối.

## 1. Một đơn có nhiều nguồn thanh toán nhưng chỉ một nghĩa vụ mua

Khách mua ba món, dùng một phần điểm tích lũy, một phần số dư trong tài khoản và trả phần còn lại bằng thẻ. Trang thanh toán có thể hiển thị một tổng “đã trả”, nhưng phía sau là ba loại quyền và ba chuỗi bằng chứng khác nhau. Điểm có thể đã bị trừ trong khi khoản thẻ chưa rõ kết quả; số dư có thể mới bị giữ chứ chưa tiêu; hoàn một món có thể phải khôi phục điểm, ghi có số dư và hoàn về thẻ ở những thời điểm khác nhau.

Nếu chỉ lưu tổng tiền của đơn, nhóm vận hành không giải thích được khách đã dùng nguồn nào, còn nguồn nào chưa hoàn, hay vì sao khách thấy thẻ đã được trả tiền nhưng điểm chưa trở lại. Nếu chỉ lưu “phương thức hiện tại”, việc đổi từ thẻ sang chuyển khoản có thể làm mất lịch sử khoản thu cũ. Cũng không thể coi một khoản thu thêm là một lần mua thêm rồi xuất gấp đôi chiếc bình cuối cùng.

Bài học tập trung vào hợp đồng nghiệp vụ để theo dõi nguồn đáp ứng của từng dòng đơn hàng. Ba câu hỏi phải được trả lời độc lập:

1. **Đơn có nghĩa vụ bao nhiêu?** Căn cứ là giá từng dòng, ưu đãi và phí của phiên đơn đã được chấp nhận.
2. **Nguồn nào đang đáp ứng phần nào?** Căn cứ là điểm, số dư hoặc khoản thu ngoài đã có hiệu lực, không phải những lựa chọn còn đang hiển thị.
3. **Nếu phạm vi mua thay đổi, khách được nhận lại gì và qua đâu?** Căn cứ là chính sách phân bổ, quyền hủy/trả và kết quả từng lần thực hiện hoàn.

Theo dõi đủ ba câu hỏi giúp bảo toàn tiền và quyền khách mà không yêu cầu BA chỉ định một công nghệ sổ cái, cơ chế khóa hay nhà cung cấp cụ thể.

## 2. Phân loại điểm và số dư trước khi gọi chúng là “tiền đã thu”

### 2.1. Điểm có thể là ưu đãi hoặc một nguồn đáp ứng

Tên gọi “điểm” không quyết định cách hạch toán nghiệp vụ của đơn. Cần chốt rõ mô hình được sản phẩm sử dụng.

| Mô hình | Tác động lên nghĩa vụ mua | Cách theo dõi ở mức đơn | Câu hỏi khi hủy/trả |
|---|---|---|---|
| Điểm đổi thành ưu đãi | Giảm giá hoặc phí theo điều kiện chương trình | Lưu ưu đãi, giá trị giảm và phân bổ xuống phần đủ điều kiện | Có khôi phục quyền điểm không, giảm có được giữ lại không, giá hoàn tính từ phân bổ nào? |
| Điểm được dùng như một nguồn đáp ứng của đơn | Không tự giảm giá đã chốt; đáp ứng một phần nghĩa vụ theo tỷ lệ quy đổi được chấp nhận | Lưu số điểm, giá trị tương đương và phần đơn do nguồn này đáp ứng | Khôi phục bao nhiêu điểm, vào lô nào, phần nào hoàn qua nguồn khác? |

Ví dụ, tổng giá sau các ưu đãi khác là 500.000 đồng, khách dùng điểm có giá trị 40.000, số dư 60.000 và trả ngoài 400.000. Với mô hình nguồn đáp ứng, nghĩa vụ vẫn là 500.000 và ba nguồn cộng thành 500.000. Với mô hình điểm giảm giá, nghĩa vụ sau điểm là 460.000; hai nguồn số dư và bên ngoài đáp ứng 460.000, còn 40.000 thuộc sổ ưu đãi. Hai mô hình có thể cùng làm khách phải trả ngoài 400.000 nhưng có căn cứ hoàn và báo cáo khác nhau.

Sai lầm là vừa trừ 40.000 khỏi giá, vừa cộng 40.000 điểm vào nguồn đã trả. Khi đó cùng một quyền điểm được dùng hai lần để làm nghĩa vụ có vẻ đã đủ.

### 2.2. Số dư cần có nguồn gốc và điều kiện sử dụng

“Số dư” có thể gồm nhiều lô: tiền khách đã nạp, tiền hoàn từ đơn cũ, khoản thưởng của chương trình hoặc khoản chỉ dùng cho một nhóm hàng. Không được suy rằng mọi lô đều có thể rút ra tiền mặt, chuyển cho người khác hoặc dùng để trả mọi loại phí.

BA cần xác định tối thiểu:

- Chủ sở hữu, tài khoản và loại lô nguồn.
- Đơn vị quản lý: đồng tiền, điểm hoặc một đơn vị quyền sử dụng khác.
- Hàng, phí và kênh được phép sử dụng.
- Thứ tự tiêu lô, hiệu lực và điều kiện hết hạn.
- Khi nào mới giữ, khi nào đã sử dụng có hiệu lực.
- Quy tắc khôi phục khi hủy/trả; có giữ thuộc tính nguồn gốc hay không.
- Thẩm quyền xử lý nếu tài khoản bị khóa, lô hết hạn hoặc nguồn đang đối chiếu.

Đây là dữ kiện phải thu thập từ chính sách sản phẩm và bên có thẩm quyền. Không dùng một quy tắc giả định trong ví dụ làm quy định chung cho mọi ví điện tử, chương trình khách hàng hoặc thị trường.

### 2.3. Giá trị tương đương không đồng nghĩa tiền mặt

Trong bài, giá trị điểm được biểu diễn bằng VND để kiểm tổng của đơn. Điều đó không biến điểm thành tiền mặt đã thu ở ngân hàng. Hồ sơ phải lưu cả **số đơn vị nguồn** và **giá trị tương đương theo phiên**. Báo cáo nguồn điểm, số dư và tiền thu ngoài cần có cột hoặc nhóm riêng; không trình bày tất cả như dòng tiền ngân hàng.

Ví dụ, khôi phục 270 điểm theo tỷ lệ mẫu 100 đồng/điểm có giá trị 27.000. Không được báo “đã chuyển 27.000 về thẻ” nếu thực tế chỉ có điểm trở lại tài khoản.

## 3. Tách nghĩa vụ, lần xử lý nguồn và phân bổ xuống dòng

### 3.1. Các đối tượng không thay thế nhau

| Đối tượng | Trả lời câu hỏi nào? | Không được dùng thay cho |
|---|---|---|
| Phiên giá của đơn | Khách đã chấp nhận mua gì, giá sau ưu đãi và phí bao nhiêu? | Tổng giá của giỏ hiện tại |
| Lựa chọn nguồn | Khách muốn dùng điểm, số dư, nguồn ngoài theo mức nào? | Bằng chứng nguồn đã bị trừ hoặc đã thu |
| Quyền giữ nguồn | Phần điểm/số dư nào tạm không còn khả dụng cho việc khác? | Khoản đã sử dụng cuối cùng |
| Lần thực hiện nguồn | Một yêu cầu giữ, sử dụng, thu, giải phóng hoặc hoàn đang tới đâu? | Toàn bộ nghĩa vụ của đơn |
| Biến động nguồn có hiệu lực | Nguồn nào thực sự giảm hoặc tăng, bao nhiêu đơn vị? | Số lần nhận thông báo |
| Phân bổ nguồn–phần hàng | Giá trị nào đang đáp ứng đơn vị hàng hoặc phí nào? | Phương thức cuối cùng hiển thị ở đầu đơn |
| Quyền nhận lại | Khách được khôi phục hoặc hoàn gì do một quyết định hủy/trả? | Một lệnh hoàn đã gửi |
| Kết quả hoàn | Phần quyền nào đã được thực hiện xong? | Nhãn “đơn đã hủy” |

Một đơn có thể đã chấp nhận hủy một dòng, đã khôi phục điểm của dòng đó, còn hoàn về thẻ chưa rõ kết quả. Trạng thái hợp lệ này không thể diễn đạt bằng duy nhất một cờ “đã hoàn”.

### 3.2. Ba góc nhìn nên bàn giao

**Sổ nghĩa vụ theo đơn:** giá trị từng đơn vị, phí, các điều chỉnh đã chấp nhận và giá trị được giữ lại cho phần còn thực hiện.

**Sổ nguồn:** giữ, tiêu, thu, giải phóng và hoàn theo từng tài khoản hoặc giao dịch gốc; có đơn vị nguồn, tiền tệ và danh tính tác động.

**Bảng phân bổ:** nối một phần nguồn đã có hiệu lực với một phần nghĩa vụ cụ thể. Bảng này giải thích vì sao trả một bình tạo quyền nhận lại 270 điểm, 54.000 số dư và 189.000 về thẻ, chứ không mặc nhiên hoàn toàn bộ 270.000 bằng tiền mặt.

Ba góc nhìn phải đối chiếu được nhưng không ghi đè lẫn nhau. Giá đã chốt không đổi chỉ vì bên ngoài trả thông báo chậm. Lịch sử đã thu không bị xóa chỉ để tổng đang giữ khớp nghĩa vụ mới sau hủy.

## 4. Chốt chính sách phối hợp nguồn trước khi thiết kế màn hình

Một nút “dùng hết điểm” chưa phải đặc tả phối hợp thanh toán. BA cần đưa các quyết định sau về mức có thể kiểm chứng.

| Nhóm quyết định | Nội dung phải chốt |
|---|---|
| Điều kiện dùng nguồn | Nguồn nào áp dụng cho hàng, phí, thuế hoặc nhóm sản phẩm nào; có giới hạn trên/dưới không? |
| Tỷ lệ và đơn vị | Quy đổi theo phiên nào, bước điểm tối thiểu, đơn vị tiền nhỏ nhất, ai chịu phần không chia hết? |
| Thứ tự | Tính ưu đãi trước hay sau, chọn điểm/số dư trước nguồn ngoài ra sao, có cho khách sửa không? |
| Giữ và tiêu | Khi nào giữ, khi nào chuyển sang đã dùng, hiệu lực giữ và điều kiện giải phóng là gì? |
| Đủ nguồn | Cần toàn bộ nguồn có kết quả nào trước chấp nhận đơn hoặc trước giao? |
| Thay đổi | Khách đổi nguồn trong lúc nguồn cũ chưa rõ thì chặn, tiếp tục hay cho ngoại lệ có kiểm soát? |
| Phân bổ | Chia tới dòng và đơn vị theo chính sách nào, phí đứng ở đâu, thứ tự làm tròn ổn định thế nào? |
| Hủy/trả | Khôi phục theo nguồn đã gán cho đơn vị hay áp dụng một thứ tự hoàn được công bố khác? |
| Ngoại lệ | Tài khoản khóa, điểm hết hạn, hoàn ngoài thất bại và nguồn mất kết nối được theo dõi bởi ai? |
| Thông tin khách | Phải hiển thị số điểm, số dư, tiền ngoài, phần đang chờ và phần đã hoàn thế nào? |

Không có một chính sách chia nguồn và hoàn nguồn duy nhất đúng cho mọi cửa hàng. Điều quan trọng là không đổi chính sách ngầm sau khi khách đã chấp nhận giá và nguồn, đặc biệt khi kết quả đổi làm khách nhận ít tiền mặt hơn hoặc mất điểm vì quá hạn xử lý.

## 5. Hồ sơ mẫu: một đơn 930.000 với ba nguồn đáp ứng

### 5.1. Giá và chính sách giả định

Cửa hàng Mây dùng mô hình **điểm là nguồn đáp ứng**, không phải một lần giảm giá bổ sung. Tất cả số tiền trong ca là VND và giá đã gồm những thành phần cần tính; không cộng thêm thuế ngoài bảng.

Đơn `MAY-930` có hai bình giữ nhiệt L1, giá 300.000/bình, và một túi L2, giá 400.000. Mã giảm toàn đơn 100.000 đã hợp lệ, được phân bổ theo tỷ trọng tiền hàng: L1 nhận giảm 60.000, L2 nhận giảm 40.000. Phí giao là 30.000.

| Thành phần | Giá trước giảm | Giảm phân bổ | Nghĩa vụ sau giảm |
|---|---:|---:|---:|
| L1: 2 bình | 600.000 | 60.000 | 540.000, tức 270.000/bình |
| L2: 1 túi | 400.000 | 40.000 | 360.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| Tổng | 1.030.000 | 100.000 | **930.000** |

Chính sách riêng của bộ dữ kiện:

Nguồn hàng ban đầu có ít nhất hai bình đủ bán và đúng một túi đủ bán. Giữ chỗ của MAY-930 bảo vệ hai bình và chiếc túi cuối; không có quyền giữ khác trên chiếc túi khi ca bắt đầu.

- Khách có 2.000 điểm khả dụng; tỷ lệ đã chấp nhận là 100 đồng/điểm, bước dùng là 1 điểm. Khách chọn 930 điểm, tương đương 93.000.
- Khách có 300.000 số dư đủ điều kiện, chọn dùng 186.000.
- Khoản còn lại 651.000 được trả qua thẻ, bằng một khoản thu `CARD-C1`.
- Cả ba nguồn được phép đáp ứng cả hàng và phí giao trong ca này.
- Nguồn được phân bổ theo cùng tỷ lệ cho mỗi phần nghĩa vụ: điểm 10%, số dư 20%, thẻ 70%. Số liệu của ca chia hết theo đơn vị nguồn.
- Đơn trả trước chỉ được tiếp tục theo cửa xác nhận của ca khi điểm và số dư đã được sử dụng có hiệu lực, khoản ngoài đã thu đủ, đồng thời quyền hàng còn hợp lệ.
- Hủy hoặc trả một phần không tính lại ưu đãi gốc; khôi phục theo nguồn đã gán cho đúng đơn vị. Phí giao không hoàn nếu vẫn thực hiện phần còn lại; hủy toàn bộ trước giao hoàn cả phí.
- Điểm của chuỗi chính chưa hết hạn ở mọi mốc; số dư khôi phục về đúng loại nguồn đủ điều kiện ban đầu. Nhánh hết hạn điểm phải có chính sách riêng, không tự suy từ ca này.

Giả định nguồn là để học cách đối chiếu. Không suy rằng mọi điểm đều được dùng trả phí hoặc mọi thẻ đều hỗ trợ giữ, thu hay hoàn theo cùng cách.

### 5.2. Ma trận nguồn xuống từng đơn vị

Đơn vị U1 và U2 là hai bình thuộc L1. Tách chúng để theo dõi quyền hủy/trả một bình; không phải tạo hai đơn mua.

| Phần nghĩa vụ | Giá trị | Điểm sử dụng | Giá trị điểm | Số dư | Thẻ |
|---|---:|---:|---:|---:|---:|
| U1: bình thứ nhất | 270.000 | 270 điểm | 27.000 | 54.000 | 189.000 |
| U2: bình thứ hai | 270.000 | 270 điểm | 27.000 | 54.000 | 189.000 |
| L2: túi | 360.000 | 360 điểm | 36.000 | 72.000 | 252.000 |
| Phí giao | 30.000 | 30 điểm | 3.000 | 6.000 | 21.000 |
| Tổng | **930.000** | **930 điểm** | **93.000** | **186.000** | **651.000** |

Mỗi hàng có tổng giá trị nguồn đúng bằng nghĩa vụ của hàng đó. Mỗi cột có tổng đúng bằng lựa chọn nguồn đã chấp nhận. Số điểm là đơn vị nguồn; cột giá trị điểm chỉ giúp kiểm tổng, không cộng thêm lần nữa.

Sau khi tiêu có hiệu lực và chưa hoàn gì, khách còn 1.070 điểm và 114.000 số dư khả dụng nếu không có biến động khác. Không đưa 930 điểm đang giữ vào “đã tiêu” rồi lại trừ thêm 930 khi xác nhận; chuyển từ giữ sang tiêu phải tiêu thụ đúng quyền cũ.

### 5.3. Khi không chia hết theo đơn vị nguồn

Phần trăm đẹp trong bảng không loại bỏ yêu cầu làm tròn ở sản phẩm thật. Nếu điểm chỉ dùng theo bước 1 điểm bằng 100 đồng, một phần gán điểm 27.050 đồng không thể vừa ghi 270,5 điểm vừa giả định hệ thống chỉ quản lý điểm nguyên.

Cần chốt một quy tắc từ trước, chẳng hạn:

1. Phân phối số **đơn vị điểm nguyên** tới các phần đủ điều kiện theo thứ tự ổn định.
2. Quy đổi lại giá trị của lượng điểm đã gán bằng tỷ lệ đã chấp nhận.
3. Phân phối số dư và nguồn ngoài để phần còn lại của từng dòng không âm, tổng các nguồn vẫn khớp.
4. Lưu kết quả cuối tới đơn vị, không chia lại từ tổng mỗi lần khách trả hàng.

Quy tắc cụ thể có thể khác, nhưng phải giữ tổng số điểm, tổng từng nguồn và tổng từng phần nghĩa vụ. Không âm thầm tặng thêm điểm, mất một đồng hoặc đổi phần dư theo thứ tự dòng trên màn hình. Nếu chưa có quy tắc khả thi cho bước nguồn và mức giá, cần báo chưa thể xác nhận tổ hợp đó, không đưa một tổng gần đúng sang thu tiền.

## 6. Vòng đời nguồn: khả dụng, giữ, sử dụng và hoàn

### 6.1. Trạng thái cần diễn đạt theo đúng đối tượng

Với điểm và số dư nội bộ, một chuỗi tham chiếu có thể là:

```mermaid
flowchart TD
    A["Khách chấp nhận giá và tổ hợp nguồn đúng phiên"] --> B["Giữ điểm và số dư theo đúng đơn vị nguồn"]
    B --> C{"Đủ bằng chứng nguồn nội bộ đã sử dụng?"}
    C -->|Chưa| D["Giữ trạng thái thật; tiếp tục hoặc bù trừ phần đã có hiệu lực"]
    C -->|Rồi| E{"Khoản ngoài đã thu đủ theo chính sách trả trước?"}
    E -->|Chưa rõ| F["Tra cùng lần thu; không tiêu lại nội bộ hoặc mở thu độc lập"]
    F -->|Có kết luận| E
    E -->|Chưa thu và có kết luận| D
    E -->|Rồi| G["Đối chiếu từng nguồn; nhận diện khoản thu thật hoặc tin lặp"]
    G --> H{"Đơn và quyền hàng còn hợp lệ tại cửa tiếp tục?"}
    H -->|Không| I["Giữ đơn dừng; giải quyết mọi nguồn theo trạng thái thật"]
    H -->|Có| J["Chốt tiếp tục một lần; giữ ma trận nguồn tới đơn vị"]
    J --> K{"Có hủy hoặc trả được chấp nhận?"}
    K -->|Chưa| L["Thực hiện đúng phần còn quyền; không nhân lượng vì thu thêm"]
    K -->|Có| M["Tính quyền nhận lại tích lũy của từng nguồn"]
    I --> M
    M --> N{"Còn lần khôi phục hoặc hoàn chưa rõ?"}
    N -->|Có| O["Tra cùng hồ sơ; giữ phần đã dành, không hoàn chồng"]
    N -->|Không| P["Chỉ thực hiện phần quyền còn thiếu qua nguồn được phép"]
    O --> Q["Đối chiếu kết quả theo từng nguồn và thông tin khách"]
    P --> Q
    L --> Q
```

Sơ đồ mô tả chính sách trả trước của ca Mây, không áp nguyên nhánh E cho thu hộ ở mục 10.3. Quyền giữ chuyển sang đã dùng phải cùng danh tính, không trừ tài khoản thêm một lần. Ở G, một khoản ngoài thật thứ hai được ghi đầy đủ nhưng không tạo lần sử dụng nội bộ thứ hai; ở O, trạng thái chưa rõ vẫn giữ ràng buộc của phần tiền có thể còn được hoàn.

Nhánh không được chấp nhận có thể giải phóng phần còn đang giữ. Nhưng **giải phóng giữ** và **khôi phục phần đã sử dụng** là hai nghiệp vụ khác nhau. Không vừa nhả quyền giữ 186.000 vừa ghi có hoàn 186.000 cho cùng phần nguồn đã chuyển sang tiêu, khiến số dư tăng hai lần.

Với nguồn ngoài, cần ánh xạ đúng ý nghĩa: mới tạo yêu cầu, được giữ hạn mức, đang thu, đã thu, chưa rõ kết quả, yêu cầu hoàn, hoàn đang chờ và hoàn thành công. Một hạn mức 651.000 được chấp thuận chưa tự là 651.000 đã thu theo chính sách trả trước của ca.

### 6.2. Chuỗi phối hợp không phải một thao tác nguyên khối

Không giả định điểm, số dư và bên thu ngoài cùng thay đổi hoặc cùng thất bại trong một thời điểm. BA cần đặc tả kết quả giữa chừng và đường giải quyết:

| Tình trạng quan sát | Kết luận được phép | Hành động không được tự làm |
|---|---|---|
| Điểm và số dư mới giữ, thẻ chưa thu | Chưa đủ nguồn có hiệu lực để giao trả trước | Báo đã trả đủ chỉ từ tổng lựa chọn |
| Điểm đã tiêu, số dư đã tiêu, thẻ chưa rõ | Đã có một phần nguồn; còn ngoại lệ cần xác minh | Tiêu lại nội bộ hoặc tạo thẻ mới toàn tổng |
| Thẻ thu đủ nhưng quyền dùng số dư thất bại | Có tiền ngoài thật nhưng tổ hợp chưa hoàn tất | Coi nguồn số dư đã thành công để ép đơn đủ |
| Nguồn đã đủ, đơn hết quyền hàng hợp lệ trước khi tiếp tục | Có nghĩa vụ xử lý tiền, chưa có quyền giao | Phục hồi giữ chiếc cuối từ nhãn đủ tiền |
| Một nguồn hoàn xong, hai nguồn còn chờ | Đã giải quyết một phần quyền | Đóng toàn bộ hoàn hoặc thực hiện lại phần đã xong |

Nếu một phần nội bộ đã có hiệu lực nhưng tổ hợp cuối không được chấp nhận, phải giữ hồ sơ bù trừ hoặc khôi phục đúng phần đó. Đơn không được xác nhận không có nghĩa mọi tác động tiền trước đó chưa từng xảy ra.

### 6.3. Hạn nguồn và hạn hàng là những cửa riêng

Hết hạn giữ điểm không tự chứng minh thẻ chưa thu. Khoản thẻ thành công cũng không tự gia hạn quyền giữ chiếc túi cuối. Đặc tả phải xác định hạn nào điều khiển cửa nào, ai có quyền gia hạn và mốc quyết định nào được bảo vệ.

Trong lúc một lần thu ngoài chưa rõ, không nhả rồi tiêu lại điểm như một cách làm mới toàn bộ giao dịch. Nếu đơn còn hiệu lực, tiếp tục đúng hồ sơ; nếu đơn đã dừng hợp lệ, theo dõi khoản ngoài đến kết luận và xử lý phần nguồn đã có hiệu lực theo chính sách dừng.

## 7. Phân biệt gửi lại yêu cầu với một tổ hợp nguồn mới

### 7.1. Danh tính cần theo dõi

Một hồ sơ phối hợp nên truy được ít nhất:

- Ý định mua và phiên đơn đã chấp nhận.
- Yêu cầu chọn tổ hợp nguồn, nội dung và phiên nền của yêu cầu.
- Tài khoản/lô điểm và số dư; các quyền giữ và biến động đã tiêu.
- Lần thử ngoài và giao dịch thu thật ở đúng tài khoản nhận, môi trường và tiền tệ.
- Phiên phân bổ nguồn tới dòng/đơn vị.
- Quyền hủy/trả, nghĩa vụ khôi phục/hoàn và các lần thực hiện.
- Dấu vết nguồn đủ điều kiện, quyết định tiếp tục và tác động hàng đã có.

Mã thông báo không thay thế mã khoản thu. Mã đơn cũng không thể dùng để bỏ tất cả khoản thu xuất hiện sau khoản đầu, vì có thể đã có hai khoản thu thật.

### 7.2. Các tình huống gửi lại

**Cùng yêu cầu, cùng nội dung:** trả lại hồ sơ hoặc kết quả hiện có. Không giữ thêm 930 điểm, trừ thêm 186.000 hoặc tạo `CARD-C2` chỉ vì khách tải lại.

**Cùng mã yêu cầu nhưng đổi số điểm, số dư hoặc nguồn ngoài:** đó là xung đột nội dung. Không ghi đè lựa chọn đã được nhận; cần luồng sửa có phiên và điều kiện rõ.

**Mã yêu cầu mới:** chưa đủ để được thu mới. Phải đọc nguồn cũ đang giữ, đã dùng hoặc còn khả năng thu, rồi tính phần được phép thay đổi.

**Hai tab cùng xác nhận:** cả hai có thể nhìn thấy cùng 2.000 điểm hoặc cùng chiếc túi cuối. Kết quả phải có một tổ hợp và một quyết định hợp lệ cho cùng ý định, không phải mỗi tab được giữ nguồn riêng rồi cả hai cùng có quyền giao.

### 7.3. Đổi nguồn khi khoản ngoài còn chưa rõ

Nếu khách muốn bỏ thẻ và dùng thêm số dư, không chỉ sửa phương thức trên đầu đơn. Cần phân biệt:

1. Ngừng phát hành tác động mới từ phía cửa hàng.
2. Nguồn ngoài đã nhận yêu cầu hủy hoặc tra cứu.
3. Đã có căn cứ kết luận nguồn cũ không còn khả năng thu trong phạm vi cần bảo vệ.

Ba kết luận không đồng nghĩa. Chính sách thận trọng có thể chờ kết luận cũ rồi mới mở tổ hợp thay thế. Nếu có ngoại lệ cho phép mở khi chưa rõ, phải định rõ rủi ro hai khoản thật, nguồn nào đáp ứng đơn, nguồn nào trở thành tiền thừa và ai theo dõi hoàn. Không gọi ngoại lệ ấy là bảo đảm không thu đôi.

## 8. Ví dụ hoàn chỉnh: thu đủ ba nguồn rồi hủy một bình

### 8.1. Chuỗi chính của MAY-930

Ca dùng đúng giá và ma trận ở mục 5. Giữ chỗ đủ hai bình và một túi còn hiệu lực; không có thu/hoàn hoặc biến động tài khoản khác. Kho chưa nhận xử lý khi hủy được chấp nhận.

| Mốc | Bằng chứng mới | Nguồn và nghĩa vụ | Kết quả đơn/hàng và thông tin khách |
|---|---|---|---|
| M1 | Khách chấp nhận giá 930.000 và tổ hợp 930 điểm + 186.000 số dư + 651.000 thẻ | Lưu phiên giá và nguồn | Một ý định mua; chưa gọi là đã trả đủ |
| M2 | Nguồn nội bộ xác nhận giữ đúng 930 điểm và 186.000 | Chưa coi quyền giữ là hai khoản đã tiêu | Không giữ thêm từ bản gửi lại M1 |
| M3 | Điểm và số dư chuyển sang đã sử dụng có hiệu lực | Đáp ứng tương đương 279.000; nguồn ngoài còn 651.000 | Chưa bàn giao trả trước |
| M4 | CARD-C1 được xác minh đã thu 651.000 | Tổng nguồn có hiệu lực tương đương 930.000 | Kiểm quyền hàng, chốt tiếp tục một lần |
| M5 | Khách hủy U1 và được chấp nhận | Giảm phần được giữ 270.000; tạo quyền 270 điểm, 54.000 số dư, 189.000 về CARD-C1 | Nhả đúng một bình, không nhả túi hoặc bình U2 |
| M6 | 270 điểm và 54.000 được khôi phục; hoàn thẻ R-C1 còn đang chờ | Nội bộ đã giải quyết; 189.000 vẫn phải theo dõi | Báo tách từng nguồn; chưa báo đã hoàn toàn bộ |
| M7 | Kho kiểm hiện trạng và bàn giao U2, L2 | Phần nguồn được giữ cho hàng/phí là 660.000 | Không giao U1 đã hủy, không dùng khoản đang phải hoàn cho phần khác |
| M8 | R-C1 hoàn thành 189.000; cùng tin thu/hoàn tới lại | Không tăng số thu hoặc hoàn, quyền U1 đã giải quyết đủ | Kết thúc đúng hồ sơ hủy một bình, không khôi phục đơn về lượng ban đầu |

Ở M6, phần hàng còn hợp lệ đã có nguồn đáp ứng 660.000 theo ma trận. Việc một lần hoàn chưa xong không buộc giả rằng khách còn thiếu 189.000, cũng không làm 189.000 trở thành tiền dùng thêm cho hàng. Cửa giao vẫn phải kiểm chính sách tiền và quyền hàng của phần còn lại.

### 8.2. Đối chiếu cuối chuỗi

| Nguồn | Đã sử dụng/thu | Đã khôi phục/hoàn | Giá trị còn giữ hợp lệ |
|---|---:|---:|---:|
| Điểm | 930 điểm, tương đương 93.000 | 270 điểm, tương đương 27.000 | 660 điểm, tương đương 66.000 |
| Số dư | 186.000 | 54.000 | 132.000 |
| Thẻ CARD-C1 | 651.000 | 189.000 | 462.000 |
| Tổng tương đương | **930.000** | **270.000** | **660.000** |

660.000 khớp U2 270.000 + túi 360.000 + phí giao 30.000. Khách còn 1.340 điểm và 168.000 số dư khả dụng nếu không có biến động khác. So với trước mua, khách đã dùng ròng 660 điểm và 132.000 số dư, không phải dùng ròng 930 điểm rồi được “hoàn tiền mặt tương đương” thay cho điểm.

Bốn lựa chọn thiết kế giải thích kết quả:

1. **Giữ điểm là nguồn, không giảm giá lần hai:** nghĩa vụ gốc 930.000 vẫn giải thích được; giá một bình vẫn là 270.000 sau mã giảm đã chốt.
2. **Gán nguồn tới đơn vị trước khi hủy:** biết ngay một bình có 270 điểm, 54.000 số dư và 189.000 thẻ; không phải chia lại trên tổng giỏ mới.
3. **Tách quyền nhận lại khỏi lần thực hiện:** M5 tạo quyền; M6 và M8 lần lượt giải quyết quyền theo nguồn. Không coi gửi R-C1 là khách đã nhận tiền.
4. **Tách tiền và quyền hàng:** nhả đúng U1, giữ U2 và túi cho đơn. Một thông báo thẻ lặp không tạo thêm bình hoặc chiếm sản phẩm cuối của người khác.

### 8.3. Nhánh biên thay thế: đơn dừng trước khi đủ căn cứ tiếp tục

Nhánh này **thay thế M4–M8**, không cộng với chuỗi đã giao. Giả sử tại M3 khoản thẻ chưa rõ. Sau đó quyết định hết hạn hợp lệ dừng toàn bộ đơn và giải phóng quyền hàng; túi cuối đã được cấp cho người mua khác. Nguồn thẻ cuối cùng xác minh CARD-C1 đã thu 651.000.

Phải ghi đủ sự thật: 930 điểm và 186.000 đã sử dụng, CARD-C1 đã thu 651.000, đơn cũ không còn quyền thực hiện. Theo chính sách hủy toàn bộ trước giao của ca, quyền nhận lại là toàn bộ 930 điểm, 186.000 số dư và 651.000 về CARD-C1. Không chỉ hoàn 651.000 rồi bỏ quên nội bộ; không hoàn 930.000 bằng thẻ trong khi thẻ chỉ có 651.000; không lấy túi của người mua sau.

Nếu chỉ có giữ nội bộ mà chưa tiêu, xử lý nhả đúng quyền giữ thay vì ghi thêm một khoản khôi phục như đã tiêu. Mỗi nguồn phải được giải quyết theo trạng thái thật của chính nó.

## 9. Theo dõi quyền hoàn tích lũy và phần còn đang xử lý

### 9.1. Các đại lượng theo từng nguồn

Trong phạm vi một đơn đã xác định đủ các khoản nguồn, có thể dùng bộ tên sau. Mọi đại lượng phải có nguồn, đơn vị, tiền tệ hoặc tỷ lệ quy đổi tương ứng.

| Ký hiệu | Ý nghĩa |
|---|---|
| `C_s` | Giá trị nguồn s đã sử dụng/thu có hiệu lực, không gồm giữ chưa tiêu/thu |
| `A_s` | Phần của nguồn s được giữ hợp lệ cho phần đơn còn thực hiện hoặc đã thực hiện |
| `R_s` | Tổng quyền khôi phục/hoàn đã được công nhận trên nguồn s, gồm cả phần đã thực hiện xong |
| `F_s` | Phần của R_s đã khôi phục/hoàn thành công |
| `B_s` | Phần của R_s còn được dành cho những lần thực hiện có thể còn tác động, chưa tính là thành công |
| `X_s` | Phần thu thật dư hoặc chưa phân bổ, còn cần xác minh/phân loại; không tự coi là đáp ứng đơn |

Ở hồ sơ đã phân loại đầy đủ theo bộ quy ước này, kiểm được `C_s = A_s + R_s + X_s`. `F_s` là phần đã thực hiện của R_s, không cộng thêm lần nữa vào vế phân loại. `B_s` cũng là phần đang được bảo vệ trong quyền chưa xong, không phải quyền mới.

Phần quyền chưa giải quyết là `R_s - F_s`. Giới hạn lý thuyết để dành thêm cho một lần hoàn là `max(0, R_s - F_s - B_s)`, đồng thời vẫn phải thỏa điều kiện nguồn, đúng giao dịch và các hạn chế liên quan. Một công thức dương không tự cấp phép bỏ qua lần hoàn cũ hoặc dùng nguồn khác.

Đối với điểm, tính và kiểm bằng số điểm gốc trước, sau đó mới đối chiếu giá trị tương đương. Không suy số điểm hoàn bằng tỷ lệ quy đổi đang áp dụng hôm nay nếu phiên đơn đã chấp nhận tỷ lệ khác.

### 9.2. Hủy toàn bộ sau khi đã hủy một bình

Đây là nhánh trước bàn giao, độc lập với M7–M8 đã giao ở chuỗi chính. Sau M5, khách hủy nốt U2 và túi; toàn bộ chưa giao, phí cũng được hoàn theo chính sách. Quyền tích lũy của đơn là toàn bộ nguồn ban đầu, không phải “toàn bộ nguồn ban đầu cộng lần hủy U1”.

Giả sử điểm và số dư của U1 đã khôi phục ở M6; 189.000 thẻ của U1 vẫn chưa rõ kết quả.

| Nguồn | Quyền tích lũy khi hủy toàn bộ | Đã hoàn thành | Đang dành/chưa rõ | Phần tối đa có thể dành thêm |
|---|---:|---:|---:|---:|
| Điểm | 930 điểm | 270 điểm | 0 | 660 điểm |
| Số dư | 186.000 | 54.000 | 0 | 132.000 |
| Thẻ | 651.000 | 0 | 189.000 | 462.000 |

Không phát thêm một khoản hoàn thẻ 651.000 độc lập chồng lên 189.000 đang chờ. Cần tra đúng hồ sơ cũ và điều phối phần 462.000 còn chưa dành theo khả năng nguồn. Nếu R-C1 sau đó thành công 189.000, chỉ chuyển phần đó từ đang dành sang hoàn thành; quyền tích lũy 651.000 không tăng.

### 9.3. Một nguồn không thể khôi phục ngay

Điểm hết hạn trong lúc chờ, tài khoản bị khóa hoặc lô số dư không còn ở trạng thái thông thường là ngoại lệ phải có chính sách. Không được âm thầm đánh dấu đã hoàn hoặc tự đổi quyền sang tiền mặt để đóng hồ sơ.

Cần giữ số đơn vị phải trả, nguồn gốc, lý do chưa giải quyết, thẩm quyền quyết định và thông tin khách phù hợp. Nếu chính sách cho một lô khôi phục với hiệu lực mới, phải lưu mối liên hệ và điều kiện đó. Nếu cần một cách giải quyết khác, phải theo quy trình được phép và sự xác nhận cần thiết; không dùng tỷ lệ điểm hôm nay hoặc tài khoản bất kỳ do một tin nhắn cung cấp để tự thay nguồn.

## 10. Hai khoản thu ngoài thật, tiền đối soát và thu hộ

### 10.1. Khoản thu ngoài thứ hai không nhân nguồn nội bộ

Nhánh độc lập của MAY-930: điểm 93.000 và số dư 186.000 đã có hiệu lực; ngoài CARD-C1 651.000, còn CARD-C2 khác danh tính cũng thu thật 651.000. Tổng nguồn tương đương là 1.581.000, trong đó tiền thẻ thật là 1.302.000.

Chính sách chọn C1 đáp ứng đơn và hoàn toàn bộ C2 vì thu thừa. Không tiêu thêm điểm, không trừ thêm số dư, không giữ hoặc giao thêm túi. Một bản tin khác mã về C1 không phải C2; phải chứng minh có hai khoản thu thật trước khi mở nghĩa vụ thừa.

Nếu tiếp đó hủy một bình theo chính sách gốc, có hai lý do hoàn ngoài khác nhau:

- 651.000 từ C2 do thu thừa.
- 189.000 từ C1 do hủy bình; đồng thời khôi phục 270 điểm và 54.000 số dư.

Tổng hoàn thẻ khi xong cả hai là 840.000, nhưng không đặt toàn bộ 840.000 vào một khoản thu chỉ 651.000. Tiền thẻ giữ ròng là 462.000; cộng điểm ròng 66.000 và số dư ròng 132.000 thành đúng 660.000. Không lấy việc “đã hoàn tiền thừa” để tước quyền nhận lại nguồn của bình hủy.

### 10.2. Tiền quyết toán về cửa hàng không phải khách trả thêm

Nếu bên thu ngoài thu 651.000 từ khách rồi chuyển ròng một số thấp hơn sau phí, đó không tự là khách trả thiếu. Cần tách khoản khách trả, chi phí của người bán và khoản đối soát chuyển về. Không giảm giá trị nguồn đã đáp ứng đơn chỉ để khớp tiền về ngân hàng ròng, rồi yêu cầu khách nộp thêm phí chưa từng chấp nhận.

Tương tự, một khoản số dư phát sinh từ hoàn đơn cũ không phải tiền ngoài được thu mới tại đơn này. Nguồn gốc của số dư cần truy được, nhưng không cộng cùng giá trị vào cả “thu ngoài đơn cũ” và “thu ngoài đơn mới” trong một phép tổng hợp dòng tiền.

### 10.3. Nếu nguồn ngoài là thu hộ khi giao

Đây là chính sách thay thế, không nối vào chuỗi đã trả thẻ. Nếu cửa hàng cho dùng 930 điểm và 186.000 số dư trước, phần 651.000 sẽ thu hộ khi giao, thì trước giao chưa có khoản thu ngoài 651.000. Quyền cho giao phải dựa trên hợp đồng thu hộ của đúng phần hàng, không giả rằng ba nguồn đều đã thu như ca trả trước.

Nếu hủy một bình trước giao theo cùng phân bổ nguồn, nội bộ cần khôi phục 270 điểm và 54.000; số phải thu hộ còn 462.000. Chưa thu 189.000 nên không hoàn thẻ hay hoàn tiền mặt 189.000. Cần bằng chứng lệnh thu hộ đã được điều chỉnh đúng kiện trước bàn giao theo chính sách đối tác.

Khi khách thực sự trả 462.000 cho người thu hộ, ghi một khoản khách trả. Đối tác sau đó chuyển tiền về là đối soát khoản ấy, không phải khách trả lần nữa. Đã giao, khách đã trả và đối tác đã chuyển tiền vẫn là ba kết luận có bằng chứng riêng.

## 11. Hồ sơ hỗ trợ và thông tin khách phải tách theo nguồn

Khách cần biết không chỉ tổng đã trả mà còn nguồn đã dùng và tiến độ trả lại. Một thông báo phù hợp ở M6 có thể là: “Đã hủy một bình. Đã khôi phục 270 điểm và 54.000 vào số dư; 189.000 về thẻ đang được xử lý.” Không nói khách đã nhận đủ 270.000 bằng tiền mặt.

Màn hình và công cụ hỗ trợ nên giải thích được:

- Giá từng dòng sau ưu đãi, phí và phiên khách chấp nhận.
- Số điểm, giá trị tương đương và tỷ lệ được dùng tại đơn.
- Số dư theo loại nguồn đã sử dụng, không chỉ tổng số dư hiện tại.
- Khoản ngoài theo giao dịch gốc và tiền tệ; không đưa dữ liệu thẻ nhạy cảm không cần thiết.
- Những phần đang giữ, đã sử dụng/thu hoặc còn chưa rõ.
- Quyền hủy/trả theo lượng cùng phân bổ nguồn phải trả lại.
- Phần đã khôi phục, phần đã hoàn ngoài, phần chưa rõ hoặc thất bại.
- Người phụ trách và mốc xử lý tiếp cho ngoại lệ.

Nhân viên không được “sửa tổng đã trả” để màn hình đẹp hơn. Mọi điều chỉnh thủ công cần căn cứ, thẩm quyền, phạm vi và dấu vết; không xóa lịch sử nguồn để che một lần trừ hoặc một khoản thu thừa.

## 12. Tiêu chí nghiệm thu theo tiền, đơn vị nguồn và quyền hàng

| Mã | Cho trước – Khi | Kết quả phải kiểm chứng |
|---|---|---|
| AC-01 | Điểm là nguồn đáp ứng; chốt MAY-930 | Nghĩa vụ 930.000; giá trị điểm tương đương 93.000 chỉ cộng một lần vào nguồn, không giảm giá thêm lần nữa |
| AC-02 | 930 điểm và 186.000 mới được giữ | Không báo đã sử dụng/thu đủ; khả dụng và phần giữ đối chiếu đúng, không trừ hai lần khi chuyển trạng thái |
| AC-03 | Điểm và số dư đã dùng, thẻ chỉ mới giữ hạn mức | Chưa đủ cửa thu của ca trả trước; không giao chỉ vì tổng hạn mức bằng tổng đơn |
| AC-04 | Một yêu cầu chọn nguồn cùng nội dung gửi lại | Không giữ, tiêu hoặc tạo khoản thu ngoài mới; trả đúng hồ sơ hiện hữu |
| AC-05 | Cùng mã yêu cầu nhưng đổi số điểm hoặc tiền tệ | Không ghi đè; trả xung đột theo luồng thay đổi, giữ lịch sử nội dung đã nhận |
| AC-06 | Hai tab cùng xác nhận cho chiếc túi cuối | Một tổ hợp và một quyền hàng hợp lệ cho cùng ý định; không dùng cùng điểm/số dư cho hai cam kết ngoài quyền |
| AC-07 | Có tin khác mã về cùng CARD-C1 | Thẻ vẫn 651.000; nhật ký nhận có thể thêm nhưng nguồn tiền và lệnh giao không tăng |
| AC-08 | Có CARD-C2 khác danh tính thu thật 651.000 | Ghi đủ tiền thật; phân loại thừa theo chính sách, không tiêu nội bộ hoặc tạo đơn thứ hai |
| AC-09 | Hủy U1 theo ma trận mẫu | Quyền nhận lại đúng 270 điểm + 54.000 số dư + 189.000 thẻ; không hoàn 300.000 giá niêm yết |
| AC-10 | Nội bộ đã khôi phục, hoàn thẻ còn chưa rõ | Hiển thị hoàn từng nguồn; không coi cả đơn hoàn xong hoặc phát thêm khoản hoàn độc lập |
| AC-11 | Sau hủy U1, hủy nốt toàn bộ trước giao | Quyền tích lũy bằng nguồn ban đầu; chỉ xử lý phần chưa xong/chưa dành, không cộng lại quyền U1 |
| AC-12 | Đảo thứ tự hiển thị dòng hoặc gửi lại yêu cầu hủy | Phân bổ phần dư và lượng nguồn gắn đơn vị không đổi; không tạo thêm quyền nhận lại |
| AC-13 | Điểm hết hạn hoặc tài khoản khóa trước khôi phục | Giữ nghĩa vụ và hồ sơ ngoại lệ theo chính sách, không báo đã hoàn hoặc tự đổi sang tiền mặt |
| AC-14 | Quyết định dừng hợp lệ thắng trước khi biết khoản thẻ | Ghi tiền thật đến muộn và giải quyết mọi nguồn; không phục hồi chiếc túi đã thuộc người mua sau |
| AC-15 | Phí nguồn làm số tiền về cửa hàng thấp hơn 651.000 | Khoản khách trả vẫn theo bằng chứng thu; không tạo nợ khách bằng chênh lệch phí người bán |
| AC-16 | Ở nhánh thu hộ, hủy U1 trước thu | Giảm lệnh thu còn 462.000 và khôi phục nội bộ; không tạo khoản hoàn ngoài cho 189.000 chưa thu |
| AC-17 | Một khoản hoàn thành công được báo lại | Tổng khôi phục/hoàn của đúng nguồn không tăng; quyền và lượng hủy không nhân đôi |
| AC-18 | Có gián đoạn sau khi ghi một nguồn nhưng trước chốt tổ hợp | Tiếp tục hoặc bù trừ đúng phần đã có hiệu lực; không bỏ nguồn vì đơn chưa xác nhận và không chạy lại toàn bộ |

Không được kết luận một ca đạt chỉ vì dòng tiền ròng cuối “có vẻ khớp” nếu điểm của khách đã bị trừ hai lần hoặc hàng đã được hứa cho hai người. Bằng chứng nghiệm thu phải cùng lúc đối chiếu giá, đơn vị nguồn, khoản thu thật, nghĩa vụ hoàn và lượng hàng.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Điểm vừa là giảm giá vừa là tiền đáp ứng | Thiếu thu giả hoặc ghi đủ tiền sai | Chốt mô hình điểm, giữ sổ ưu đãi và sổ nguồn riêng |
| Chỉ lưu tổng nguồn tại đầu đơn | Không xác định được hoàn một đơn vị từ đâu | Lưu phân bổ tới phần hàng/phí theo chính sách đã chấp nhận |
| Gộp mọi lô số dư thành tiền mặt giống nhau | Hoàn sai thuộc tính hoặc cấp quyền rút không có căn cứ | Giữ loại, nguồn gốc, điều kiện và quy tắc khôi phục của lô |
| Quyền giữ được cộng như đã tiêu rồi lại trừ khi xác nhận | Số dư/điểm giảm hai lần | Theo dõi chuyển trạng thái trên cùng danh tính và kiểm số đơn vị thực tế |
| Thẻ đã thu thì cho cả tổ hợp thành công | Che nguồn nội bộ thất bại hoặc hết hiệu lực | Kiểm kết quả từng nguồn trước cửa xác nhận của ca |
| Thẻ chưa rõ thì mở một thẻ mới toàn tổng | Thu đôi và có thể bỏ phần nội bộ đã dùng | Tra cùng lần cũ, tính đúng phần còn được phép, có chính sách ngoại lệ rõ |
| Dùng tỷ lệ đổi điểm hôm nay để hoàn đơn cũ | Trả sai số điểm hoặc thay quyền lợi sau mua | Dùng đơn vị và tỷ lệ của phiên đã chấp nhận |
| Chia phần dư theo dòng đang đứng đầu màn hình | Đổi thứ tự làm đổi quyền hoàn | Dùng thứ tự ổn định và lưu phân bổ cuối tới đơn vị |
| Hủy một bình thì hoàn hết bằng thẻ | Vượt nguồn thẻ hoặc biến điểm thành tiền không được phép | Theo nguồn đã gán và chính sách; không suy tổng hoàn thành nguồn ngoài |
| Hoàn ngoài xong thì đóng mọi nguồn | Khách không lấy lại điểm hoặc số dư | Theo dõi nghĩa vụ và kết quả độc lập cho từng nguồn |
| Hủy toàn bộ sau hủy một phần là mở lại tổng ban đầu | Hoàn chồng lên phần đã trả hoặc đang chờ | Tính quyền tích lũy rồi trừ phần đã xong và đang dành |
| Đơn chưa xác nhận nên bỏ nguồn đã có hiệu lực | Tiền/điểm khách mất khỏi trách nhiệm xử lý | Có hồ sơ nguồn giữa chừng và đường bù trừ đúng trạng thái |
| Khoản thu thứ hai được coi là mua thêm | Giữ/giao vượt tồn, mất sản phẩm cuối | Ghi tiền thừa và quyền hoàn riêng; mua thêm cần ý định được chấp nhận |
| Chuyển tiền thu hộ hoặc quyết toán được cộng thành khách trả thêm | Tạo thu thừa giả, có thể hoàn nhầm | Liên kết đối soát với khoản thu khách đã có, tách phí người bán |
| Điểm hết hạn thì tự đóng quyền khôi phục | Khách mất quyền chỉ vì chậm xử lý nội bộ | Áp dụng chính sách đã công bố, giữ ngoại lệ và thẩm quyền giải quyết |
| Chỉ chống lặp số tiền, không chống lặp quyền hàng | Tổng tiền đúng nhưng có hai lệnh giao hoặc hai giữ chỗ | Nghiệm thu tác động nguồn và tác động đơn/hàng theo từng danh tính |

## 14. Bài thực hành

Mỗi bài là một bộ dữ kiện riêng; không cộng nguồn hoặc kết quả giữa các bài.

### Bài 1. Cùng số phải trả ngoài nhưng hai mô hình điểm

Giá hàng và phí trước xét điểm là 500.000, không có ưu đãi khác. Khách muốn dùng 400 điểm, tỷ lệ mẫu 100 đồng/điểm, số dư 60.000 và nguồn ngoài 400.000. Xét hai thiết kế thay thế: A coi điểm là nguồn đáp ứng; B coi 40.000 giá trị điểm là giảm giá hợp lệ rồi chỉ thu số dư và nguồn ngoài.

Nộp bảng nghĩa vụ sau điểm, các nguồn đáp ứng và khoản điểm cần theo dõi ở mỗi thiết kế. Chỉ ra sai lầm nếu thiết kế B vẫn cộng thêm 40.000 điểm vào tổng đã trả. Có thể suy chỉ từ số ngoài 400.000 rằng hai thiết kế có cùng quy tắc hoàn hay không?

<details>
<summary>Tự đối chiếu Bài 1</summary>

A có nghĩa vụ 500.000, nguồn điểm tương đương 40.000 + số dư 60.000 + ngoài 400.000 = 500.000. B có nghĩa vụ 460.000 sau giảm, nguồn số dư 60.000 + ngoài 400.000 = 460.000; điểm thuộc hồ sơ ưu đãi và quyền khôi phục theo chính sách riêng.

Trong B, cộng thêm điểm thành nguồn sẽ tạo tổng 500.000 so với nghĩa vụ 460.000, tức cùng quyền điểm vừa giảm nghĩa vụ vừa đáp ứng nghĩa vụ. Không tự tạo một quyền hoàn tiền thừa 40.000 từ lỗi mô hình ấy.

Không suy hai thiết kế hoàn giống nhau. Cần biết phân bổ giảm/nguồn, điều kiện khôi phục điểm, phần đủ điều kiện và chính sách hủy/trả. Số ngoài bằng nhau không chứng minh nguồn gốc quyền lợi bằng nhau.

</details>

### Bài 2. Hủy một đơn vị và hoàn theo ba nguồn

Đơn độc lập `BT-NGUON-2` gồm 2 áo, mỗi áo sau mọi giảm giá là 180.000, một túi sau giảm 240.000 và phí 30.000. Tổng 630.000. Điểm là nguồn đáp ứng, 100 đồng/điểm; đã dùng 630 điểm tương đương 63.000, số dư 126.000 và một khoản thu ngoài 441.000. Ba nguồn được gán 10%–20%–70% cho từng đơn vị/phí; tất cả chia hết. Khách được chấp nhận hủy một áo trước giao, giữ ưu đãi và không hoàn phí vì còn giao phần khác.

Nộp ma trận nguồn của một áo và phần còn giữ; tính điểm, số dư, ngoài phải trả lại. Khi nội bộ đã khôi phục nhưng khoản ngoài chưa rõ kết quả, khách nên thấy gì? Viết ba tiêu chí nghiệm thu cho giá đơn vị, tiến độ từng nguồn và bản gửi lại.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Một áo 180.000 được gán 180 điểm tương đương 18.000, số dư 36.000 và nguồn ngoài 126.000. Hủy áo tạo đúng ba quyền này, không hoàn cả 180.000 về thẻ và không dùng giá trước giảm.

Phần còn giữ là áo 180.000 + túi 240.000 + phí 30.000 = 450.000. Nguồn còn đáp ứng gồm điểm tương đương 45.000, số dư 90.000 và ngoài 315.000. Tổng 450.000, không có nợ mới chỉ vì đã trả lại một phần nguồn.

Khi nội bộ đã xong, thông báo đã khôi phục 180 điểm và 36.000 số dư, 126.000 ngoài còn đang xử lý; không báo đã hoàn đủ. Ba tiêu chí mẫu: hủy đúng một áo tạo quyền 180 điểm/36.000/126.000; chỉ kết quả ngoài thành công mới tăng đã hoàn ngoài; gửi lại cùng yêu cầu không trả thêm điểm, số dư hoặc mở khoản ngoài độc lập.

</details>

### Bài 3. Hủy toàn bộ khi một lần hoàn ngoài chưa rõ

Đơn độc lập `BT-NGUON-3` ban đầu 700.000, gồm hàng và phí; điểm là nguồn đáp ứng. Đã dùng điểm tương đương 70.000, số dư 140.000, ngoài 490.000. Một phần hàng 200.000 đã được chấp nhận hủy theo phân bổ 10%–20%–70%. Điểm tương đương 20.000 và số dư 40.000 của phần đó đã khôi phục thành công; một lần hoàn ngoài 140.000 đã gửi nhưng chưa rõ kết quả.

Sau đó hủy nốt toàn bộ trước giao. Chính sách mẫu hoàn cả phí và không giữ khoản nào; không có tác động khác. Nộp bảng quyền tích lũy, đã thành công, đang dành và phần tối đa có thể dành thêm theo nguồn. Có được gửi thêm một lệnh hoàn ngoài 490.000 độc lập không? Nếu lần 140.000 thành công sau đó, thay đổi cột nào?

<details>
<summary>Tự đối chiếu Bài 3</summary>

| Nguồn, theo giá trị tương đương | Quyền tích lũy | Đã thành công | Đang dành/chưa rõ | Tối đa dành thêm |
|---|---:|---:|---:|---:|
| Điểm | 70.000 | 20.000 | 0 | 50.000 |
| Số dư | 140.000 | 40.000 | 0 | 100.000 |
| Ngoài | 490.000 | 0 | 140.000 | 350.000 |

Không gửi thêm 490.000 độc lập chồng lên 140.000 còn khả năng hoàn. Phần 350.000 là giới hạn chưa dành, không tự cho phép bỏ hồ sơ cũ hoặc bỏ điều kiện nguồn. Cần theo dõi cùng quyền tích lũy và điều phối phần chưa được thực hiện đúng khả năng nguồn.

Khi lần 140.000 hoàn thành, cột đã thành công ngoài tăng 140.000, cột đang dành của lần ấy giảm 140.000; quyền tích lũy vẫn 490.000. Nếu chưa có lần khác, phần chưa dành vẫn 350.000. Điểm cần kiểm bằng số đơn vị nguồn và tỷ lệ của đơn; bảng trên dùng giá trị tương đương để so tổng, không cấp phép đổi điểm sang tiền mặt.

</details>

### Bài 4. Hai khoản ngoài thật và chiếc cuối đã nhả

Đơn độc lập `BT-NGUON-4` trị giá 600.000, đã dùng điểm tương đương 60.000 và số dư 120.000; phần ngoài theo lựa chọn là 420.000. Có hai khoản ngoài E1 và E2 khác danh tính cùng thu thật 420.000; chính sách dùng E1 đáp ứng đơn, E2 là thu thừa. Lần hoàn E2 420.000 đang chưa rõ. Trước giao, quyết định hủy toàn bộ hợp lệ chốt, hoàn mọi nguồn gồm phí và giải phóng sản phẩm cuối. Khách khác sau đó giữ sản phẩm ấy.

Nộp tổng nguồn thật, quyền nhận lại tích lũy theo nguồn và phần ngoài chưa dành nếu chỉ E2 đang được hoàn. Nêu vì sao không phục hồi đơn cũ khi nhận lại thông báo E1. Viết bốn tiêu chí cho: hai khoản thật; không nhân nội bộ; hoàn đang chờ; quyền người mua sau.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Tổng nguồn tương đương là 60.000 + 120.000 + 420.000 + 420.000 = **1.020.000**; tiền ngoài thật 840.000. Hủy toàn bộ làm phần được giữ cho bán bằng 0. Phải khôi phục toàn bộ đơn vị điểm tương ứng 60.000, số dư 120.000, và giải quyết 840.000 ngoài theo hai khoản gốc.

Nếu chưa có hoàn thành công và E2 đang dành 420.000, ngoài còn tối đa 420.000 chưa dành từ E1. Không phát một khoản ngoài 840.000 mới độc lập, không hoàn 600.000 trên một nguồn chỉ 420.000 và không tiêu thêm nội bộ vì E2 đã thu.

Tin E1 lặp không tạo khoản thu thứ ba, quyền nhận lại mới hoặc quyền hàng. Sản phẩm cuối đã thuộc người mua sau; xử lý tiền của đơn cũ không thu hồi quyền đó. Bốn tiêu chí mẫu: ghi đủ E1/E2 840.000; nguồn nội bộ chỉ có một lần sử dụng theo đơn; lần E2 chưa rõ vẫn được theo dõi trong hạn mức và không hoàn độc lập lần hai; tác động thu/hoàn gửi lại không phục hồi giữ chỗ của đơn đã hủy.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao cùng một số phải trả ngoài có thể xuất phát từ hai mô hình điểm khác nhau và không chứng minh cùng chính sách hoàn?
2. Chuyển số dư từ đang giữ sang đã sử dụng khác gì giải phóng giữ hoặc khôi phục sau sử dụng?
3. Vì sao tỷ lệ nguồn ở đầu đơn chưa đủ để xử lý hoàn một món có phần dư theo bước điểm nguyên?
4. Khi một nguồn hoàn thành còn nguồn khác chưa rõ, điều gì quyết định được đóng phần nào của quyền khách?
5. Vì sao R_s đã bao gồm F_s và B_s, và điều gì xảy ra nếu cộng cả ba như ba quyền độc lập?
6. Một khoản thẻ thật thứ hai hoặc tiền đối tác thu hộ chuyển về có làm nguồn nội bộ và quyền giữ hàng thay đổi giống nhau không?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Điểm có thể giảm nghĩa vụ hoặc đáp ứng nghĩa vụ chưa giảm. Cả hai đều có thể để lại cùng phần ngoài, nhưng giá từng đơn vị, nguồn đã dùng và quyền khôi phục khác nhau. Phải truy chính sách cùng phiên chấp nhận; không suy chính sách hoàn từ riêng số tiền thẻ.
2. Chuyển từ giữ sang dùng tiêu thụ đúng quyền đã giữ; không tiếp tục trừ khả dụng như một lần sử dụng mới. Giải phóng chỉ trả lại phần còn giữ chưa tiêu, còn khôi phục giải quyết phần đã sử dụng theo quyết định hủy/trả. Làm cả nhả và ghi có cho cùng phần đã chuyển sẽ tăng nguồn hai lần.
3. Phần trăm có thể tạo phần lẻ điểm mà nguồn không quản lý được. Cần lưu số điểm nguyên và giá trị tương đương của từng phần lượng sau quy tắc phần dư; chia lại từ tổng khi trả sẽ khiến cùng món đổi quyền hoặc hoàn hết không khớp tổng ban đầu.
4. Bằng chứng thành công của từng nguồn chỉ kết thúc đúng phần quyền liên quan. Điểm và số dư có thể xong trong khi thẻ còn nghĩa vụ đang chờ; khách phải thấy kết quả tách nguồn và công việc chưa xong vẫn có người theo dõi. Giao xong hàng không thay bằng chứng hoàn thẻ.
5. R_s là tổng quyền đã công nhận; F_s là phần đã xong, B_s là phần còn được dành trong quyền chưa xong. Cộng lại sẽ đếm cùng quyền nhiều lần và có thể hoàn vượt. Phần còn được dành thêm là tối đa R_s − F_s − B_s khi không âm, đồng thời phải kiểm điều kiện và hạn mức nguồn.
6. Không. Khoản thẻ thứ hai khác danh tính là tiền thật mới cần ghi và phân loại thừa; nó không làm khách dùng điểm, số dư hoặc mua hàng lần hai. Chuyển tiền đối soát thu hộ lại là bước của khoản khách đã trả, không tạo khoản khách trả mới. Cả hai đều không tự cấp thêm sản phẩm cuối.

</details>

## 16. Checklist nghiệm thu

- [ ] Chốt điểm là giảm giá hay nguồn đáp ứng; một giá trị không vừa giảm nghĩa vụ vừa cộng vào nguồn đã trả.
- [ ] Giữ số đơn vị điểm, tỷ lệ quy đổi theo phiên và loại/lô số dư; không báo tất cả như tiền mặt thu ở ngân hàng.
- [ ] Mỗi quyền giữ, sử dụng, giải phóng và khôi phục có danh tính; chuyển trạng thái không trừ hoặc cộng nguồn hai lần.
- [ ] Ma trận tới đơn vị/phí có tổng từng hàng khớp nghĩa vụ, từng cột khớp nguồn có hiệu lực và phần dư ổn định.
- [ ] Lựa chọn nguồn hoặc thẻ chỉ giữ hạn mức không được báo là tổ hợp đã thu đủ; cửa tiếp tục kiểm riêng quyền hàng.
- [ ] Thử cùng yêu cầu gửi lại, cùng mã khác nội dung và hai tab; không nhân nguồn nội bộ, đơn hoặc giữ chỗ.
- [ ] Phân biệt tin khác mã của cùng khoản ngoài với hai khoản thu thật; ghi tiền thừa mà không tăng lượng mua hoặc dùng lại ưu đãi.
- [ ] Hủy một đơn vị dùng giá và nguồn đã gán; phí được giữ hoặc hoàn theo chính sách của đúng nhánh.
- [ ] Đối chiếu từng R_s, F_s, B_s; hủy toàn bộ sau hủy một phần chỉ xử lý phần quyền chưa xong và chưa dành.
- [ ] Hoàn chưa rõ, điểm hết hạn hoặc tài khoản khóa giữ nghĩa vụ cùng người phụ trách; không báo đã xong hoặc tự đổi sang tiền mặt.
- [ ] Thử tiền muộn sau dừng và thu hộ trước thu; không lấy hàng của người mua sau hoặc hoàn khoản ngoài chưa từng thu.
- [ ] Thông tin khách nêu riêng điểm, số dư, ngoài đã giải quyết/còn chờ; đối soát và phí không trở thành lần khách trả thêm.

## 17. Bản bàn giao nghiệp vụ cần giải thích được gì?

Một bản phân tích nguồn thanh toán đủ để nhóm thực hiện và vận hành dùng phải giải thích được từng con số mà không dựa vào lời nói của người viết:

- Điểm đang làm giảm giá hay đang đáp ứng một nghĩa vụ đã chốt.
- Số dư thuộc tài khoản/lô nào, được phép dùng và khôi phục theo điều kiện nào.
- Mỗi nguồn mới giữ, đã sử dụng/thu hay còn chưa rõ; có bằng chứng và danh tính tương ứng.
- Mỗi đơn vị hàng và mỗi khoản phí được đáp ứng từ nguồn nào, theo phiên nào, bằng bao nhiêu đơn vị nguồn.
- Khi hủy/trả một phần, quyền tích lũy và phần chưa giải quyết của từng nguồn là bao nhiêu.
- Nếu một nguồn chậm hoặc không thể hoàn ngay, ai còn trách nhiệm và khách đang được thông báo điều gì.
- Vì sao gửi lại, hai tab hoặc một khoản thu ngoài thêm không nhân điểm, số dư, nghĩa vụ bán hoặc quyền sản phẩm cuối.

Đích cuối không phải gom ba nguồn thành một nhãn “đã thanh toán”. Đích cuối là cùng một đơn chỉ được đáp ứng đúng mức, mọi nguồn thật có lịch sử truy được, và từng quyền nhận lại của khách được thực hiện đúng đơn vị, đúng nguồn, đúng một lần.

## 18. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách một sản phẩm cụ thể quản lý số dư và hoàn nguồn, không xác lập chính sách cho mọi chương trình điểm. Tỷ lệ 10%–20%–70%, tỷ lệ đổi điểm và quy tắc giữ giá của Mây là giả định riêng đã nêu trong bài, không phải quy tắc mặc định của Shopify hoặc Stripe.

1. [Shopify Help Center — Store credit](https://help.shopify.com/en/manual/customers/store-credit): Tra số dư gắn tài khoản, tiền tệ, điều kiện sử dụng, hạn và lịch sử biến động; đối chiếu vì sao phải giữ loại nguồn và chính sách khôi phục.
2. [Shopify Help Center — Managing created gift cards](https://help.shopify.com/en/manual/products/gift-card-products/manage-purchased-gift-cards): Tra lịch sử sử dụng, hoàn khi phối hợp nhiều phương thức và ngoại lệ nguồn hết hạn/vô hiệu; không đồng nhất phiếu, số dư và điểm chỉ vì cùng giá trị tương đương.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, tổng hạn mức theo khoản thu gốc, nguồn nhận hoàn và kết quả đang chờ/thất bại; dùng để tách quyền nhận lại khỏi lần thực hiện bên ngoài.
