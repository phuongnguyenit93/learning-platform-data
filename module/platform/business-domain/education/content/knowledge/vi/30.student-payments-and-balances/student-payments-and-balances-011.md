# Biên lai, chứng từ điều chỉnh và dấu vết đối soát

> **Trọng tâm bài học:** Nối biên lai, điều chỉnh và phiên đối soát thành chuỗi bằng chứng từ dòng tiền đến đúng nghĩa vụ đào tạo của người học. **Nguyên tắc cốt lõi:** Sửa đúng loại sai lệch bằng sự kiện có căn cứ và giữ lịch sử gốc; không lấy việc có biên lai làm bằng chứng rằng mọi khoản đã được phân bổ, đối soát hoặc hoàn tất.

## Mục tiêu học tập

- Phân biệt biên lai với khoản phải thu, giao dịch thanh toán, hóa đơn và chứng từ điều chỉnh.
- Truy ngược một số dư đến đúng khoản thu, lần đăng ký hoặc lần thi, cơ sở đào tạo và phiên bản chính sách áp dụng.
- Thiết kế quy tắc sửa sai không xóa bằng chứng gốc, không thu hoặc hoàn tiền hai lần.
- Giải thích các chênh lệch giữa sổ người học, hệ thống thu tiền và sao kê.
- Kiểm chứng bộ hồ sơ điều chỉnh, phân bổ lại và hoàn tiền bằng số dư từng nguồn cùng tiêu chí nghiệm thu có thể kiểm tra.

## 1. Mục tiêu và phạm vi

Trong quản lý đào tạo, một khoản tiền có thể đi qua nhiều hồ sơ: thông báo học phí, giao dịch ngân hàng, biên lai, phân bổ vào khoản phải thu, quyết định miễn giảm và lệnh hoàn tiền. Người học cần biết mình đã nộp bao nhiêu, còn phải nộp gì; cơ sở đào tạo cần giải thích được từng biến động mà không làm mất lịch sử.

Bài này thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, phân tích nghiệp vụ quản lý đào tạo từ tuyển sinh đến tốt nghiệp. Trọng tâm là bằng chứng thu tiền, điều chỉnh nghĩa vụ tài chính của người học và chuỗi đối soát giữa hồ sơ đào tạo với dòng tiền. Không trình bày lại các kỹ thuật BA cơ bản hay hướng dẫn hạch toán, thuế.

Các mã, mức tiền và quy tắc dưới đây là **tình huống học tập giả định**, không phải chính sách chung cho mọi trường. Tên gọi, điều kiện phát hành và giá trị pháp lý của từng loại chứng từ phải được cơ sở xác nhận theo chế độ áp dụng; không mặc định một PDF mang tên “biên lai” thay thế được hóa đơn hoặc chứng từ pháp lý khác.

## 2. Tách đúng các đối tượng trước khi nối dấu vết

| Đối tượng | Câu hỏi được trả lời | Quan hệ nghiệp vụ cần giữ |
|---|---|---|
| Khoản phải thu | Người học phải trả gì, vì lý do nào? | Liên kết nghĩa vụ học phí, lệ phí tuyển sinh, phí thi hoặc khoản khác với căn cứ phát sinh |
| Giao dịch thanh toán | Có tiền được xác nhận thu hay chưa? | Phương thức, kênh thu, mã giao dịch bên ngoài, bên trả tiền và bên thụ hưởng |
| Biên lai thu | Cơ sở xác nhận đã thu khoản tiền nào? | Tham chiếu giao dịch thu đã đủ điều kiện xác nhận và số tiền được chứng nhận |
| Phân bổ thanh toán | Tiền đã thu được dùng để thanh toán khoản phải thu nào? | Một giao dịch có thể phân bổ cho nhiều khoản; một khoản có thể nhận nhiều lần thanh toán |
| Hóa đơn hoặc chứng từ tương ứng | Nghĩa vụ chứng từ đối với dịch vụ được thực hiện thế nào? | Quản lý theo loại chứng từ và chế độ của cơ sở; không suy ra từ trạng thái biên lai |
| Chứng từ điều chỉnh công nợ | Vì sao nghĩa vụ phải trả tăng hoặc giảm? | Tham chiếu khoản phải thu gốc, quyết định có thẩm quyền và chính sách áp dụng |
| Chứng từ sửa sai biên lai | Thông tin xác nhận thu nào cần sửa, thay thế hoặc hủy theo quy trình? | Giữ liên kết với biên lai gốc và phân biệt sửa thông tin với đảo dòng tiền |
| Giao dịch hoàn hoặc đảo thu | Có tiền thực sự ra khỏi cơ sở hoặc khoản thu bị bên thu hồi lại không? | Liên kết khoản thu gốc, phê duyệt, kết quả thực hiện và bằng chứng ngân hàng/quỹ |

Không suy luận rằng tạo biên lai làm tăng nghĩa vụ học phí. Nghĩa vụ đã phát sinh từ nghiệp vụ đào tạo và chính sách thu; biên lai là một phần của bằng chứng thu. Ngược lại, sửa địa chỉ trên biên lai thường không làm thay đổi số tiền phải trả.

Trong một số cơ sở, một chứng từ có thể kiêm nhiều vai trò. Khi đó vẫn phải chỉ rõ vai trò nào tạo biến động số dư, vai trò nào chỉ cung cấp bằng chứng, tránh cộng tiền hai lần.

### 2.1. Gắn khoản thu với đúng đơn vị đào tạo

- **Học phần** là đơn vị nội dung trong chương trình, ví dụ Cơ sở dữ liệu. Mã học phần không xác định được người học đã đăng ký lần nào.
- **Lớp học phần** là lần tổ chức giảng dạy cụ thể trong một kỳ, có lịch và danh sách người học.
- **Kỳ học** là bối cảnh thời gian quản lý; một người học có thể nộp tiền cho nhiều kỳ trong một giao dịch.
- **Lần đăng ký** là hồ sơ một người học đăng ký một lớp học phần. Học lại cùng học phần có lần đăng ký khác, không ghi đè nghĩa vụ của lần trước.
- **Lần thi** là một lần dự thi cụ thể. Phí thi lại nếu có phải dẫn đến đúng lần thi và căn cứ đăng ký thi, không chỉ dẫn đến tên học phần.

Ví dụ: tiền học phí của `DK-301` tại lớp `LHP-CSDL-261-02`, kỳ `2026-1`, và phí thi của `LT-221-02` thuộc lần đăng ký cũ `DK-221` là hai khoản khác nhau. Chúng có thể nằm trên cùng một biên lai nhưng phải có hai dòng phân bổ riêng.

Ngoài định danh người học, mọi khoản cần xác định **cơ sở chịu trách nhiệm thu, đơn vị thụ hưởng và đồng tiền**. Nếu hai cơ sở dùng chung cổng thanh toán, việc cùng mã người học chưa đủ để chuyển công nợ hoặc tiền giữa hai cơ sở. Phải có nghiệp vụ chuyển được phép và dấu vết riêng.

## 3. Khi nào được phát hành biên lai?

Một luồng điển hình là:

```mermaid
flowchart TD
    A["Khoản phải thu có căn cứ đào tạo"] --> B["Người trả khởi tạo thanh toán"]
    B --> C["Kênh thu gửi kết quả"]
    C --> D{"Đủ bằng chứng và chưa ghi nhận?"}
    D -->|"Chưa đủ bằng chứng"| E["Lưu hồ sơ tra soát, chờ xác minh"]
    E --> D
    D -->|"Cùng giao dịch đã ghi nhận"| F["Lưu dấu vết lặp, không tăng tiền"]
    D -->|"Đủ và là giao dịch mới"| G["Ghi nhận khoản thu"]
    G --> H["Phát hành biên lai theo chính sách cơ sở"]
    H --> I["Phân bổ đúng khoản phải thu"]
    I --> J["Đối soát dòng tiền, chứng từ và nghĩa vụ"]
```

Thứ tự phát hành và phân bổ có thể khác giữa các cơ sở. Chẳng hạn, cơ sở có thể phát hành biên lai cho khoản tạm thu chưa phân bổ, nhưng biên lai phải thể hiện đúng tính chất đó. Quy tắc phát hành phải xác định rõ bằng chứng đủ để công nhận khoản thu, không dựa đơn thuần vào màn hình người học báo “thành công”.

### 3.1. Các trạng thái phải được theo dõi độc lập

| Đối tượng | Ví dụ trạng thái | Điều không được suy ra tự động |
|---|---|---|
| Thanh toán | Khởi tạo, chờ xác nhận, xác nhận thu, thất bại, bị đảo một phần/toàn bộ | Chờ xác nhận không phải đã thu |
| Biên lai | Nháp, đã phát hành, bị thay thế, hủy theo quy trình | Đã phát hành không có nghĩa đã khớp sao kê |
| Phân bổ | Chưa phân bổ, phân bổ một phần, phân bổ đủ, đã điều chỉnh | Phân bổ đủ không chứng minh tiền đã về ngân hàng |
| Đối soát | Chưa kiểm tra, khớp, có chênh lệch, đang xử lý, đã xử lý | Đã xử lý không nhất thiết là khớp; có thể là ngoại lệ được phê duyệt |
| Hoàn tiền | Đề nghị, phê duyệt, đang thực hiện, đã hoàn, thất bại | Phê duyệt hoàn không có nghĩa người nhận đã nhận tiền |

Tên trạng thái có thể thay đổi. Ý nghĩa cần giữ là không gộp “có chứng từ”, “đã thực hiện dòng tiền” và “đã đối soát” thành một cờ hoàn tất.

### 3.2. Một số điều kiện kiểm soát

- Giao dịch được xác thực đến đúng tài khoản hoặc quỹ của cơ sở.
- Mã giao dịch bên ngoài chưa được ghi nhận thành một khoản thu khác trong cùng phạm vi định danh của kênh.
- Số tiền và đồng tiền được lưu rõ; không tự làm tròn để biến chênh lệch thành số không.
- Xác định riêng người trả tiền và người học được hưởng khoản nộp. Phụ huynh, doanh nghiệp tài trợ hoặc đơn vị học bổng có thể là bên trả.
- Khi chưa nhận diện được người học hoặc khoản phải thu, áp dụng quy trình tiền chưa xác định/chưa phân bổ được cơ sở cho phép; không gán cho người trùng tên.
- Số biên lai được cấp trong phạm vi sê-ri, cơ sở và kỳ đánh số đã quy định. Bản tải lại cùng một biên lai không được tính là một lần thu mới.

Việc cổng thanh toán gửi lại cùng kết quả nhiều lần chỉ làm bổ sung dấu vết tiếp nhận, không được sinh thêm khoản thu hoặc số biên lai có hiệu lực cho cùng khoản tiền. Nếu chính sách cho phép tách một khoản thu thành nhiều chứng từ, tổng số tiền được chứng nhận phải có quy tắc kiểm soát riêng, không chồng lấn.

## 4. Nội dung cần lưu để biên lai có thể được giải thích

Một bản hiển thị cho người học có thể ngắn gọn, nhưng hồ sơ nghiệp vụ phía sau cần đủ các nhóm thông tin sau:

| Nhóm | Thông tin tiêu biểu | Lý do cần giữ |
|---|---|---|
| Định danh chứng từ | Mã nội bộ, số và sê-ri hiển thị, loại chứng từ, cơ sở phát hành | Phân biệt chứng từ, tránh trùng số giữa các cơ sở |
| Chủ thể | Mã người học, tên tại thời điểm phát hành, bên trả tiền, đơn vị thu | Không nhầm người chuyển khoản với người có công nợ |
| Giá trị | Số tiền, đồng tiền, phương thức thu, nội dung thu | Đọc được khoản thu mà không phải suy từ số dư hiện tại |
| Thời gian | Thời điểm giao dịch, thời điểm xác nhận thu, ngày chứng từ, thời điểm phát hành | Giải thích giao dịch sát hạn hoặc được đối soát muộn |
| Liên kết | Mã khoản thu, mã giao dịch ngân hàng/cổng thu, các dòng phân bổ và khoản phải thu | Truy từ biên lai đến bằng chứng tiền và căn cứ đào tạo |
| Căn cứ | Quyết định thu, cơ sở áp dụng, mã và phiên bản chính sách; phiên bản mẫu chứng từ khi cần | Tái hiện lý do thu tại thời điểm phát sinh |
| Lịch sử | Người lập/phát hành, kênh thực hiện, trạng thái, chứng từ thay thế hoặc điều chỉnh | Giải thích sửa sai và xác định bản có hiệu lực |

Không lấy tên, địa chỉ hoặc biểu phí mới nhất để âm thầm dựng lại bản đã phát hành. Cần giữ bản thể hiện tại thời điểm phát hành và cho biết thay đổi nào được thực hiện bằng chứng từ kế tiếp. Một tệp được tải lại có thể mang ngày tải mới nhưng vẫn phải nhận diện là bản của chứng từ cũ.

Định danh khoản phải thu phải đi xuyên suốt đến biên lai và điều chỉnh. Chỉ ghi “học phí kỳ 1” sẽ không đủ khi người học có học lại, đăng ký bổ sung hoặc chuyển lớp giữa kỳ.

## 5. Chứng từ điều chỉnh: sửa đúng loại sai lệch

### 5.1. Điều chỉnh nghĩa vụ phải trả

Ví dụ: cơ sở phê duyệt giảm học phí, hủy khoản phí thi do lần thi bị hủy, hoặc xác định thiếu học phí theo quyết định hợp lệ. Khi đó cần điều chỉnh khoản phải thu, gồm:

1. Khoản phải thu gốc và phần giá trị còn được phép điều chỉnh.
2. Số tăng/giảm, đồng tiền, lý do và ngày có hiệu lực nghiệp vụ.
3. Hồ sơ đào tạo liên quan: lần đăng ký, lần thi hoặc đối tượng thu khác.
4. Cơ sở áp dụng, phiên bản chính sách và quyết định phê duyệt.
5. Người đề nghị, người phê duyệt và bằng chứng đi kèm.
6. Ảnh hưởng đến phân bổ hiện có, tiền nộp thừa và khả năng hoàn tiền.

Nếu học phí đã được trả đủ rồi mới giảm, hệ thống có thể phát sinh tiền nộp thừa. Việc giảm học phí chưa tự tạo ra giao dịch hoàn tiền. Khoản thừa được giữ để xử lý theo chính sách, chuyển sang nghĩa vụ khác nếu được phép, hoặc hoàn sau phê duyệt.

Mỗi phiên bản chính sách cần có phạm vi cơ sở, đối tượng và thời gian hiệu lực. “Phiên bản mới nhất” chưa chắc là phiên bản áp dụng: chính sách của cơ sở có thể xét ngày đăng ký, ngày quyết định, khóa tuyển sinh hoặc ngày phát sinh nghĩa vụ. Căn cứ chọn phiên bản phải được ghi cùng chứng từ, đặc biệt khi quyết định được nhập muộn hoặc có hiệu lực hồi tố.

### 5.2. Sửa thông tin hoặc thay thế biên lai

Ví dụ: tên người nộp tiền trên biên lai bị sai, trong khi khoản thu và người học được ghi nhận đúng. Quy trình sửa thông tin cần giữ biên lai gốc, lý do, bản sửa/thay thế và liên kết giữa hai bản. Không phát sinh thêm khoản thu, không giảm học phí chỉ để sửa một chuỗi ký tự.

Nếu sai người học được hưởng khoản nộp, vấn đề sâu hơn lỗi trình bày. Cần xác minh người trả, bằng chứng và quyền chuyển phân bổ. Khi được duyệt, thực hiện đảo phân bổ cũ, phân bổ lại, cập nhật trạng thái chứng từ theo quy trình. Không sửa âm thầm mã người học trên hồ sơ gốc vì sẽ làm mất lịch sử số dư của cả hai người.

### 5.3. Đảo khoản thu hoặc hoàn tiền

- **Đảo khoản thu**: khoản trước đó được xác nhận thu không còn giá trị một phần hoặc toàn bộ, ví dụ ngân hàng xác nhận giao dịch bị đảo. Cần xem nghĩa vụ đã thanh toán có bị mở lại không và xử lý biên lai liên quan theo quy định.
- **Hoàn tiền**: cơ sở thực hiện trả tiền cho bên được nhận. Có thể xuất phát từ tiền nộp thừa hoặc một quyết định hoàn hợp lệ. Cần lệnh hoàn, thẩm quyền, bên nhận, tài khoản/quỹ chi và bằng chứng hoàn thành.

Hủy biên lai do lỗi chứng từ không đồng nghĩa đã trả tiền; hoàn tiền cũng không làm biến mất sự kiện đã thu trước đó. Nếu một chính sách yêu cầu cập nhật trạng thái biên lai khi hoàn, vẫn phải giữ khoản thu gốc và chuỗi liên kết hoàn để giải thích lịch sử.

### 5.4. Ma trận xử lý nhanh

| Sự kiện | Hồ sơ biến động chính | Việc phải tránh |
|---|---|---|
| Giảm học phí theo quyết định | Điều chỉnh khoản phải thu; điều chỉnh phân bổ nếu cần | Ghi tiền âm trên giao dịch thu để giả lập giảm nghĩa vụ |
| Đổi thông tin hiển thị trên biên lai | Hồ sơ sửa/thay thế chứng từ | Sinh thêm khoản thu khi phát hành bản thay thế |
| Chuyển khoản thu từ người học A sang B | Đảo phân bổ A, phân bổ B, chứng từ liên quan theo chính sách | Sửa mã A thành B và mất lịch sử |
| Ngân hàng đảo giao dịch đã ghi nhận | Sự kiện đảo thu; mở lại phần nghĩa vụ phù hợp | Giảm khoản phải thu để che thiếu tiền |
| Hoàn một phần tiền nộp thừa | Giao dịch hoàn liên kết khoản thu và số dư được phép hoàn | Đánh dấu đã hoàn ngay khi mới phê duyệt |
| Cổng thu gửi trùng thông báo | Dấu vết nhận thông báo lặp | Thu hai lần hoặc phát hành hai chứng từ có hiệu lực chồng lấn |

## 6. Dấu vết đối soát phải nối được ba lớp

### 6.1. Lớp dòng tiền

So sánh khoản thu nội bộ với giao dịch ngân hàng, cổng thanh toán hoặc quỹ thu. Cần nhận diện tài khoản thụ hưởng, mã tham chiếu, số tiền, đồng tiền, ngày giao dịch và ngày ghi có/chi thực tế.

Một giao dịch không có mã người học không nên bị coi là không có tiền. Tiền có thể đã có nhưng chưa xác định được chủ thể. Ngược lại, ảnh chụp chuyển khoản của người học chỉ là bằng chứng đề nghị tra soát, không tự thay thế việc xác minh với nguồn thu.

### 6.2. Lớp khoản thu và chứng từ

Kiểm tra giao dịch đủ điều kiện xác nhận thu đã có biên lai cần phát hành chưa; mỗi biên lai đang có hiệu lực có dẫn đến khoản thu thật không; bản bị thay thế có được loại khỏi tập chứng từ có hiệu lực nhưng vẫn giữ lịch sử không.

Phân biệt rõ **số lượng bản tải xuống** với số lượng chứng từ. Một người học tải biên lai năm lần vẫn chỉ có một biên lai nghiệp vụ nếu không có sự kiện thay thế hợp lệ.

### 6.3. Lớp công nợ đào tạo

Kiểm tra tiền đã thu có được phân bổ đúng người học, cơ sở, khoản phải thu, kỳ, lần đăng ký hoặc lần thi không. Dấu vết phải đi được theo cả hai chiều:

```text
Sao kê/kết quả cổng thu
  ↔ Khoản thu nội bộ
  ↔ Biên lai và lịch sử sửa chứng từ
  ↔ Phân bổ thanh toán
  ↔ Khoản phải thu và điều chỉnh
  ↔ Lần đăng ký/lần thi + quyết định + chính sách của cơ sở
```

Khớp số tiền ở lớp dòng tiền chưa chứng minh lớp công nợ đúng. Thu đúng 3.000.000 đồng nhưng gán sang người học khác vẫn là sai lệch nghiêm trọng.

### 6.4. Một phiên đối soát lưu gì?

Một phiên đối soát nên lưu phạm vi cơ sở/tài khoản/kênh, khoảng thời gian, thời điểm lấy dữ liệu, tập bản ghi nguồn hoặc tham chiếu bất biến đến chúng, quy tắc khớp, từng cặp hoặc nhóm khớp và các chênh lệch. Ngoài ra cần người xử lý, bằng chứng, quyết định xử lý và lịch sử mở lại ngoại lệ.

Khớp không nhất thiết là quan hệ một-một. Một khoản quyết toán của cổng thu có thể gộp nhiều giao dịch; một khoản chuyển tiền có thể thanh toán nhiều nghĩa vụ. Hồ sơ phải giải thích được nhóm khớp chứ không cố ép hai số tiền bằng nhau.

Nếu cổng thu khấu trừ phí trước khi chuyển tiền, phải phân biệt số người học trả, phí theo thỏa thuận và số cơ sở nhận. Ví dụ giả định người học trả 1.000.000 đồng, phí do cơ sở chịu 10.000 đồng, tiền nhận 990.000 đồng: chênh 10.000 đồng không tự trở thành nợ của người học. Cách đối soát phụ thuộc thỏa thuận phí của cơ sở với kênh thu.

## 7. Sản phẩm mẫu: thu đủ, giảm nghĩa vụ rồi hoàn một phần

### 7.1. Dữ kiện

Cơ sở đào tạo `CS-A` theo dõi người học `SV-027`, tất cả giá trị bằng VND:

| Mã | Nội dung | Số tiền |
|---|---|---:|
| `PT-301` | Học phí học phần Cơ sở dữ liệu tại lớp `LHP-CSDL-261-02`, kỳ `2026-1`, lần đăng ký `DK-301` | 6.000.000 |
| `PT-221-02` | Phí thi lại Toán 1, lần thi `LT-221-02`, thuộc lần đăng ký cũ `DK-221`, kỳ `2025-2` | 300.000 |

Học phí theo chính sách giả định `CS-A/HP/v3`; phí thi theo `CS-A/THI/v2`. Cơ sở không thu phí giao dịch trong tình huống này. Người học chưa có khoản nợ hoặc tiền có khác và không thực hiện chuyển đổi ngoại tệ.

Hai khoản chuyển tiền đã được ngân hàng xác nhận vào tài khoản của `CS-A`:

- `GD-01`: 4.000.000 đồng, biên lai `BL-01`; phân bổ toàn bộ vào `PT-301`.
- `GD-02`: 2.300.000 đồng, biên lai `BL-02`; phân bổ 2.000.000 vào `PT-301` và 300.000 vào `PT-221-02`.

Sau đó, cơ sở ban hành quyết định `QD-08` hỗ trợ giảm **20% học phí gốc của riêng `PT-301`**, theo chính sách hỗ trợ giả định `CS-A/HT/v1`. Quyết định không giảm phí thi, không hủy lần đăng ký và không thay đổi kết quả đào tạo. Cơ sở cho phép hoàn tiền nộp thừa sau phê duyệt; khoản hoàn trong tình huống được xác nhận đã chi thành công.

### 7.2. Các sự kiện phải được ghi riêng

1. Hai khoản phải thu tạo tổng nghĩa vụ 6.300.000 đồng.
2. Thu `GD-01`, phát hành `BL-01`, phân bổ 4.000.000; còn phải trả 2.300.000.
3. Thu `GD-02`, phát hành `BL-02`, phân bổ như trên; nghĩa vụ được thanh toán đủ.
4. Tạo điều chỉnh `DC-08`, giảm `PT-301` một khoản `6.000.000 × 20% = 1.200.000` đồng, dẫn đến `QD-08` và `CS-A/HT/v1`.
5. Điều chỉnh phân bổ: giải phóng 1.200.000 đồng từ phần học phí của `GD-02`. Sau đó `GD-02` còn phân bổ 800.000 cho học phí và 300.000 cho phí thi, còn 1.200.000 chưa phân bổ để xử lý hoàn.
6. Phê duyệt và thực hiện khoản hoàn `HT-08` là 1.200.000 đồng; liên kết với phần tiền của `GD-02`, quyết định và bằng chứng chi. Phần tiền chờ hoàn được giữ chỗ để không bị dùng hai lần; chỉ khi chi được xác nhận mới ghi hoàn thành và giảm tiền thực giữ lại.

Việc chọn giải phóng từ `GD-02` là quy tắc giả định của ví dụ; cơ sở khác có thể chọn cách truy nguồn khác. Dù chọn cách nào cũng phải chỉ ra đúng phần tiền được giải phóng và không dùng lại phần đã hoàn.

### 7.3. Tự đối chiếu số dư

Trong ví dụ đơn giản này, quy ước:

```text
Nghĩa vụ thuần = Khoản phải thu gốc + Điều chỉnh tăng − Điều chỉnh giảm
Tiền giữ lại = Thu đã xác nhận − Thu bị đảo − Hoàn đã xác nhận
Chênh lệch tài khoản = Nghĩa vụ thuần − Tiền giữ lại

Chênh lệch dương: còn phải trả.
Chênh lệch âm: tiền có vượt nghĩa vụ trong phạm vi tài khoản được phép bù trừ.
```

| Mốc | Nghĩa vụ thuần | Tiền giữ lại | Chênh lệch | Diễn giải |
|---|---:|---:|---:|---|
| Trước thu | 6.300.000 | 0 | 6.300.000 | Còn phải trả toàn bộ |
| Sau `GD-01` | 6.300.000 | 4.000.000 | 2.300.000 | Còn phải trả một phần |
| Sau `GD-02` | 6.300.000 | 6.300.000 | 0 | Thu đủ |
| Sau `DC-08`, trước hoàn | 5.100.000 | 6.300.000 | -1.200.000 | Có tiền nộp thừa |
| Sau hoàn `HT-08` | 5.100.000 | 5.100.000 | 0 | Không còn nợ hoặc tiền có |

Sau cùng, học phí thuần là 4.800.000 đồng, phí thi là 300.000 đồng. Tổng phân bổ còn hiệu lực là `4.000.000 + 800.000 + 300.000 = 5.100.000` đồng. Tiền thực giữ lại là `4.000.000 + 2.300.000 − 1.200.000 = 5.100.000` đồng.

`BL-02` vẫn chứng minh sự kiện đã thu 2.300.000 đồng. Không sửa số tiền gốc thành 1.100.000 đồng để che phần đã hoàn; hồ sơ liên kết thể hiện khoản hoàn 1.200.000 đồng và trạng thái chứng từ theo quy trình của cơ sở. Nếu quy định chứng từ yêu cầu thêm bản điều chỉnh, bản đó cũng phải dẫn đến `BL-02`, không thay thế lịch sử dòng tiền bằng một con số mới.

Phương trình trên dùng cho tài khoản có cùng cơ sở, đồng tiền và phạm vi bù trừ được phép. Trong thực tế, tổng chênh lệch bằng không có thể che việc một khoản còn nợ trong khi tiền khác bị hạn chế sử dụng. Vì vậy phải kiểm tra cả từng khoản phải thu và từng nguồn tiền; không tự bù tiền tài trợ có điều kiện vào học phí hoặc phí thi ngoài phạm vi tài trợ.

### 7.4. Bộ tiêu chí nghiệm thu cho hồ sơ đầu-cuối

Đầu ra của ví dụ gồm hai khoản thu đã xác nhận, hai biên lai gốc, điều chỉnh `DC-08`, lịch sử phân bổ và hoàn `HT-08`. Phiên đối soát giả định `DS-08` nối các bằng chứng ngân hàng với bộ hồ sơ này; đây là mã minh họa bổ sung, không phải một giao dịch thu/chi mới.

| Mã | Given: trạng thái đầu vào | When: sự kiện | Then: kết quả phải nghiệm thu |
|---|---|---|---|
| AC-01 | `PT-301` là 6.000.000 và `PT-221-02` là 300.000, chưa thu | Ngân hàng xác nhận `GD-01` | Một khoản thu 4.000.000, một `BL-01`, phân bổ 4.000.000 vào `PT-301`; tổng còn phải trả 2.300.000 |
| AC-02 | Đã có `GD-01`, chưa có `GD-02` | Xác nhận `GD-02` 2.300.000 | Một `BL-02`; phân bổ 2.000.000 vào `PT-301`, 300.000 vào đúng `LT-221-02`; chênh lệch bằng 0 |
| AC-03 | Hai khoản đã thanh toán đủ; có `QD-08` hợp lệ | Ghi `DC-08` theo `CS-A/HT/v1` | Chỉ giảm `PT-301` 1.200.000; học phí còn 4.800.000, phí thi giữ 300.000; thu gốc vẫn 6.300.000 |
| AC-04 | Sau `DC-08`, tiền dư 1.200.000 nằm trong nguồn `GD-02` | Giải phóng phân bổ và duyệt `HT-08` | `GD-02` còn phân bổ 1.100.000; giữ riêng 1.200.000 cho lệnh hoàn; chưa giảm tiền giữ lại khi mới duyệt |
| AC-05 | `HT-08` đã duyệt, đang giữ riêng 1.200.000 | Có bằng chứng chi thành công | Ghi hoàn 1.200.000 đúng một lần; tiền giữ lại 5.100.000, tổng phân bổ 5.100.000; `BL-02` giữ số thu gốc 2.300.000 |
| AC-06 | Chuỗi thu, điều chỉnh, phân bổ và hoàn đầy đủ | Chốt `DS-08` | Truy được từ nguồn ngân hàng đến `GD-01/GD-02`, `BL-01/BL-02`, `DC-08`, `HT-08`, hai khoản phải thu và chính sách; lưu người chốt cùng thời điểm, phạm vi và bằng chứng |
| AC-07 | Nhánh độc lập sau AC-04: kênh chi trả kết quả thất bại dứt điểm, đã xác minh không chi | Ghi kết quả `HT-08` | Không ghi hoàn thành, tiền giữ lại vẫn 6.300.000 và chênh lệch -1.200.000; việc bỏ giữ riêng hay thử lại phải có quyết định và mã lần thực hiện, không tự sinh thêm khoản hoàn |

AC-07 là nhánh ngoại lệ, không cộng vào kết quả thành công của AC-05. Nếu kênh chỉ báo chưa rõ kết quả, phải tiếp tục tra soát và giữ kiểm soát phần tiền, không coi là thất bại để chi lại ngay.

**Ba lựa chọn thiết kế cần giải thích khi bàn giao:**

1. **Tách điều chỉnh nghĩa vụ khỏi hoàn tiền:** `DC-08` giải thích quyền được giảm, còn `HT-08` chứng minh tiền đã chi. Nhờ đó người học có thể thấy tiền dư trong thời gian chờ hoàn mà không bị hiển thị sai rằng đã nhận tiền.
2. **Giữ dòng phân bổ đến từng lần đăng ký/lần thi:** Chỉ học phí `DK-301` được giảm; không lan 20% sang phí thi của `DK-221`. Liên kết đúng lần phát sinh ngăn việc dùng học lại hoặc thi lại để ghi đè lịch sử.
3. **Giữ bản thu gốc và chính sách đã áp dụng:** Không dựng lại `BL-02` thành số tiền ròng 1.100.000 và không tự chuyển `DC-08` sang bản chính sách mới nhất. Chuỗi thu 2.300.000, giải phóng 1.200.000 và hoàn 1.200.000 giải thích được cả tiền lẫn căn cứ tại thời điểm xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Phải kiểm tra và cách sửa |
|---|---|---|
| Dùng ảnh chuyển khoản của người học để đánh dấu đã thu | Nhầm bằng chứng đề nghị với xác nhận của nguồn thu; giao dịch thất bại vẫn có thể làm hết nợ giả | Kiểm tra tài khoản thụ hưởng, trạng thái ngân hàng, mã tham chiếu, thời điểm ghi có; mở hồ sơ tra soát và chỉ xác nhận thu khi đủ bằng chứng theo chính sách |
| Sao kê có tiền chưa biết của ai nhưng gán ngay cho người trùng tên | Thiếu định danh người hưởng; làm sai công nợ của hai người học | Đối chiếu nội dung chuyển, người gửi, hồ sơ tuyển sinh/người học; giữ khoản chưa nhận diện rồi lưu lịch sử nhận diện và phân bổ khi được xác minh |
| Gộp hai khoản cùng số tiền và cùng ngày thành một khoản | Dùng số tiền/ngày làm định danh; có thể bỏ sót một khoản thu thật | So mã giao dịch độc lập, bên trả, tài khoản và dấu vết nguồn; xác định hai khoản thật hay một bản ghi lặp, không gộp chỉ vì trùng số tiền |
| Cổng thu báo thành công nhưng quyết toán về thiếu thì tăng nợ người học | Không tách phí, độ trễ quyết toán hoặc giao dịch gộp; người học bị đòi thêm tiền đã trả | Kiểm tra phí theo thỏa thuận, thời gian quyết toán, giao dịch giữ/đảo, nhóm gộp; ghi chênh lệch có phân loại và căn cứ, không mặc định tăng nợ |
| Biên lai đúng tiền nhưng gán vào lần đăng ký cũ vì chỉ so tên học phần | Bỏ định danh lần học lại, kỳ và lớp học phần; tổng tài khoản đúng nhưng khoản mới vẫn còn nợ | Xác minh dòng phân bổ và yêu cầu được duyệt; đảo phân bổ sai, phân bổ đúng lần đăng ký, lưu lịch sử và kiểm tra nợ từng khoản sau sửa |
| Giảm học phí sau khi kỳ thu khóa bằng cách sửa đè dữ liệu cũ | Không xét thẩm quyền và ngày hiệu lực; báo cáo đã chốt không tái hiện được | Kiểm tra quyền mở lại hoặc ghi điều chỉnh ở kỳ xử lý theo cơ sở; tạo chứng từ điều chỉnh được phép, giữ cả ngày hiệu lực và ngày ghi nhận |
| Lệnh hoàn thất bại nhưng vẫn đánh dấu đã hoàn hoặc lập lệnh mới ngay khi chưa rõ kết quả | Nhầm phê duyệt/kết quả gửi lệnh với chi thành công; gây thiếu tiền giả hoặc chi trùng | Đối chiếu kết quả kênh chi, tài khoản nhận, mã lần thực hiện; giữ trạng thái chưa hoàn thành, tra soát kết quả chưa rõ rồi mới quyết định thử lại có kiểm soát |
| Đã hoàn rồi vẫn duyệt yêu cầu tương tự từ số dư cũ | Không trừ tổng đã hoàn và phần đang giữ riêng; tiêu cùng một khoản tiền hai lần | Kiểm tra phần còn được hoàn theo nguồn, khoản đang dành cho lệnh khác và phạm vi phê duyệt; giữ riêng và ghi thay đổi nhất quán, lưu kết quả từ chối hoặc xử lý tiếp |

Một chênh lệch chỉ được đóng khi có lý do và bằng chứng. “Chỉnh cho khớp” bằng cách sửa số tiền gốc làm hỏng cả hồ sơ tài chính lẫn khả năng giải quyết khiếu nại của người học.

## 9. Kiểm soát lịch sử, quyền hạn và dữ liệu cá nhân

### 9.1. Bất biến nghiệp vụ cần bảo vệ

- Mỗi biến động số dư phải có một nguyên nhân nghiệp vụ, chứng từ hoặc sự kiện có thẩm quyền tương ứng.
- Dữ liệu đã phát hành không bị xóa âm thầm; sửa sai tạo lịch sử và quan hệ với bản trước.
- Tổng phân bổ còn hiệu lực không vượt số tiền còn sử dụng được của nguồn thu. Phần đã hoàn, bị đảo hoặc đang dành riêng cho lệnh hoàn không được đồng thời phân bổ cho nghĩa vụ mới.
- Tổng giảm không vượt phạm vi được quyết định cho phép. Quyết định giảm, số có thể hoàn và tiền đã hoàn là ba giá trị cần kiểm tra riêng.
- Một lần nhận lại thông báo kết quả hoặc gửi lại yêu cầu phát hành không tạo thêm biến động tiền.
- Hai người cùng phê duyệt hoàn hoặc cùng phân bổ không được tiêu thụ một phần số dư hai lần. Kiểm tra số dư phải đi cùng việc giữ chỗ/ghi nhận thay đổi một cách nhất quán.
- Mở lại phiên đối soát không sửa đè kết quả cũ; cần biết ai mở lại, vì sao và phiên nào thay thế kết luận trước.

### 9.2. Phân tách trách nhiệm theo cơ sở

Đơn vị đào tạo xác nhận sự kiện như hủy lần đăng ký hoặc hủy lần thi. Bộ phận có thẩm quyền xác định quyền miễn giảm, hoàn hoặc truy thu. Bộ phận thu/đối soát xác nhận dòng tiền và tính đầy đủ của chứng từ. Không mặc định một người có quyền nhập kết quả đào tạo cũng có quyền xóa nợ hoặc hoàn tiền.

Cơ sở cần quy định mức tiền và loại ngoại lệ phải phê duyệt thêm. Hành động sửa số tài khoản nhận hoàn sau khi đã duyệt cần được kiểm tra lại theo quy trình, thay vì coi là cập nhật thông tin vô hại.

### 9.3. Dấu vết tối thiểu của một hành động

```text
Mã sự kiện + mã đối tượng bị tác động
Người thực hiện/vai trò + cơ sở chịu trách nhiệm
Thời điểm ghi nhận + ngày có hiệu lực nghiệp vụ
Hành động + lý do + giá trị thay đổi cần thiết
Quyết định/phê duyệt + phiên bản chính sách áp dụng
Liên kết chứng từ gốc, chứng từ kế tiếp và bằng chứng nguồn
Kết quả thực hiện + mã tương quan để truy toàn bộ chuỗi
```

Dấu vết không phải chỗ sao chép tràn lan thông tin nhạy cảm. Chứng từ và sao kê phải được phân quyền; phần hiển thị cho người học hoặc bên trả tiền chỉ gồm thông tin họ được phép xem. Không suy ra phụ huynh có quyền xem mọi khoản của người học chỉ vì đã nộp một giao dịch. Thông tin tài khoản nhận hoàn nên được che phù hợp và chỉ mở đầy đủ cho người có nhiệm vụ xác minh.

## 10. Tác động đến tiến trình học tập và tốt nghiệp

Một số cơ sở dùng trạng thái tài chính để xét quyền đăng ký, dự thi hoặc hoàn tất thủ tục tốt nghiệp. Điều kiện này phải thuộc chính sách của đúng cơ sở và phiên bản, không gắn cứng vào việc “đã có biên lai”.

Ví dụ, tiền đã thu nhưng chưa phân bổ cần được xử lý theo quy tắc của cơ sở: được tạm công nhận trong thời gian tra soát hay vẫn chờ hoàn tất. Hệ thống không được tự chọn một trong hai chỉ vì có tổng tiền dương. Tương tự, một khoản đang tranh chấp hoặc được hoãn thu có thể có cách xét điều kiện riêng nếu chính sách quy định.

Khi tài chính gửi kết quả cho nghiệp vụ đào tạo, cần kèm phạm vi đánh giá, ngày chốt, trạng thái ngoại lệ và phiên bản chính sách. Sau một giao dịch bị đảo, cơ sở phải biết cần đánh giá lại điều kiện nào; không tự động xóa kết quả học tập hay bằng đã cấp chỉ vì số dư đổi.

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, tất cả giá trị bằng VND; không cộng vào tình huống `SV-027`. Mã chính sách đều giả định và chỉ áp dụng trong cơ sở nêu ở từng bài.

1. **Nhận diện khoản thu và chứng từ.** `CS-B` có khoản học phí `PT-B1` 3.000.000 thuộc `DK-B1`, kỳ `2026-1`. Theo `CS-B/THU/v1`, mỗi giao dịch xác nhận tạo một biên lai. Ngân hàng xác nhận `GD-B1` và `GD-B2`, mỗi giao dịch 1.500.000, đều vào đúng tài khoản; cổng thu gửi lại kết quả `GD-B1` một lần. Yêu cầu: lập bảng từng lần tiếp nhận với kết quả xử lý; nêu số khoản thu, số biên lai có hiệu lực, tổng phân bổ và nợ còn lại nếu phân bổ toàn bộ vào `PT-B1`.
2. **Đối soát quyết toán gộp.** `CS-D` có năm giao dịch độc lập, mỗi giao dịch thu học phí 1.000.000 và đã phân bổ đúng, có biên lai đủ. Theo hợp đồng kênh thu `CS-D/KENH/v2`, cơ sở chịu phí 10.000 mỗi giao dịch. Một khoản quyết toán `QT-D1` về ngân hàng 4.950.000, kèm danh sách đúng năm giao dịch, không có khoản bị đảo/giữ. Yêu cầu: lập dòng đối chiếu thu gộp, phí, tiền nhận; xác định công nợ người học có cần tăng không; liệt kê bằng chứng để đóng phiên khớp.
3. **Sửa phân bổ khi học lại.** Tại `CS-E`, trước khi ghi nhận `GD-E1`, người học có `DK-E1` kỳ `2025-2` còn nợ 1.200.000 và `DK-E2` kỳ `2026-1` còn nợ 2.400.000 cho hai lần học cùng học phần nhưng hai lớp khác nhau. Sau đó `GD-E1` thu 2.400.000, đã phân bổ 1.200.000 vào mỗi lần. Sau xác minh, yêu cầu của bên trả và phê duyệt theo `CS-E/PB/v1` xác nhận toàn bộ khoản thu dành riêng cho `DK-E2`, không trả nợ cũ. Yêu cầu: lập các dòng đảo/phân bổ lại, tính nợ từng lần và tổng nợ sau sửa; nêu cách liên kết biên lai gốc, hồ sơ sửa chứng từ nếu cần và bằng chứng phê duyệt.
4. **Thiết kế kiểm soát hai yêu cầu hoàn đồng thời.** `CS-F` có nghĩa vụ 900.000, đã thu nguồn cá nhân `GD-F1` 1.100.000 và nguồn tài trợ `GD-F2` 400.000. Phân bổ hiện tại: cá nhân 500.000, tài trợ 400.000, nên cá nhân còn 600.000 chưa phân bổ. Theo `CS-F/HT/v3`, chỉ tiền cá nhân chưa phân bổ được hoàn sau duyệt; tiền tài trợ không được hoàn cho người học. Hai nhân viên cùng yêu cầu hoàn 600.000 từ `GD-F1`; yêu cầu `YC-F1` giữ riêng tiền trước, `YC-F2` đến sau khi việc giữ riêng đã thành công. Sau đó khoản hoàn của `YC-F1` được ngân hàng xác nhận chi 600.000. Yêu cầu: viết ít nhất ba tiêu chí Given–When–Then cho giữ riêng, yêu cầu thứ hai và xác nhận chi; tính tiền giữ lại, phần còn có thể hoàn và nợ cuối cùng; nêu xử lý nếu thay bằng kết quả chi chưa rõ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Lần đầu `GD-B1` tạo khoản thu/biên lai 1.500.000; `GD-B2` cũng tạo một khoản/biên lai riêng; lần lặp `GD-B1` chỉ bổ sung dấu vết tiếp nhận, tham chiếu khoản thu đã có. Kết quả là **2 khoản thu, 2 biên lai có hiệu lực, phân bổ 3.000.000 và nợ 0**. Hai giao dịch thật không bị gộp vì trùng số tiền; thông báo lặp không trở thành giao dịch mới vì cùng định danh nguồn.
2. Đối chiếu `5 × 1.000.000 = 5.000.000`; phí cơ sở chịu `5 × 10.000 = 50.000`; nhận ròng `5.000.000 − 50.000 = 4.950.000`. Không tăng nợ người học vì từng người đã trả đủ và hợp đồng quy định cơ sở chịu phí. Hồ sơ đóng khớp gồm danh sách năm giao dịch, bằng chứng thu/biên lai và phân bổ, bảng phí theo hợp đồng phiên bản v2, chứng từ quyết toán `QT-D1`, sao kê ghi có cùng kết quả đối chiếu nhóm. Số nhận ròng không được dùng để sửa số thu trên từng biên lai.
3. Đảo phân bổ 1.200.000 khỏi `DK-E1`, giữ phần 1.200.000 đã đúng tại `DK-E2`, rồi phân bổ thêm 1.200.000 vào `DK-E2`. Nợ cuối: `DK-E1` **1.200.000**, `DK-E2` **0**, tổng **1.200.000**, không thay đổi so với tổng nợ trước sửa vì tổng tiền không đổi. Giữ `GD-E1` 2.400.000 và biên lai gốc; hồ sơ sửa/phụ lục/thay thế chứng từ nếu chính sách yêu cầu phải dẫn đến bản gốc, các dòng phân bổ trước/sau, hai lần đăng ký, yêu cầu bên trả và phê duyệt v1. Không sửa âm thầm kỳ học hoặc giảm nợ cũ vì đó không phải quyết định miễn giảm.
4. Tiêu chí tối thiểu:
   - Given `GD-F1` còn 600.000 chưa phân bổ, When duyệt `YC-F1`, Then kiểm tra và giữ riêng 600.000 trong một thao tác nghiệp vụ nhất quán; chưa ghi đã chi.
   - Given số khả dụng của `GD-F1` sau giữ riêng bằng 0, When `YC-F2` yêu cầu thêm 600.000, Then không tạo khoản giữ riêng/hoàn mới, lưu lý do từ chối hoặc chờ xử lý; không chuyển sang lấy 400.000 tài trợ.
   - Given lệnh hoàn của `YC-F1` đang giữ riêng 600.000, When xác nhận chi thành công, Then chuyển phần giữ riêng thành hoàn đã xác nhận đúng một lần và liên kết bằng chứng ngân hàng; tiếp nhận lại cùng kết quả không giảm tiền lần nữa.

   Cuối cùng tiền giữ lại `1.100.000 + 400.000 − 600.000 = 900.000`; phân bổ còn hiệu lực 900.000; nợ 0 và phần còn được hoàn theo dữ kiện bằng 0. Nếu kết quả chi chưa rõ thì chưa giảm tiền giữ lại (vẫn 1.500.000), tiếp tục giữ kiểm soát 600.000 và tra soát bằng mã lệnh, không giải phóng để yêu cầu thứ hai chi lại. Tiền đang giữ không phải tiền khả dụng mới dù chênh lệch tài khoản vẫn là -600.000.

</details>

## Câu hỏi tự kiểm tra

Dùng lại dữ kiện ở mục 7, không cộng thêm vào kết quả cuối của tình huống gốc:

1. Cổng thu gửi lại thông báo của `GD-02` hai lần. Cần lưu dấu vết gì, và các số nào phải giữ nguyên?
2. Giả sử `HT-08` mới được phê duyệt nhưng chưa chi. Số tiền giữ lại là bao nhiêu? Phần 1.200.000 đồng có được đồng thời dùng cho một khoản học phí mới không?
3. Giả sử tên người trả trên `BL-01` sai, nhưng số tiền và phân bổ đúng. Có cần giảm `PT-301` hoặc hoàn tiền không?
4. Sau khi đã hoàn `HT-08`, sao kê phát hiện `GD-01` bị ngân hàng đảo toàn bộ. Với giả định không có giao dịch khác và học phí thuần vẫn là 4.800.000 đồng, chênh lệch tài khoản là bao nhiêu?
5. Khi một chính sách mới `CS-A/HT/v2` được công bố, có được dựng lại `DC-08` theo tỷ lệ mới chỉ vì đây là bản mới nhất không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Lưu lần tiếp nhận và mã nguồn liên quan, nhận diện cùng giao dịch; khoản thu, tổng tiền, phân bổ và biên lai có hiệu lực không tăng thêm. Vì không có dòng tiền mới, thông báo lặp không phải căn cứ tạo khoản thu mới.
2. Tiền giữ lại vẫn là 6.300.000 đồng vì chưa có hoàn đã xác nhận. Nghĩa vụ thuần là 5.100.000 đồng. Phần 1.200.000 đồng đang dành cho lệnh hoàn không được đồng thời tiêu dùng ở khoản mới; muốn đổi mục đích phải xử lý lệnh hoàn và thẩm quyền liên quan trước.
3. Xử lý sửa/thay thế chứng từ theo quy trình, không tạo biến động nghĩa vụ hay tiền chỉ vì lỗi tên hiển thị.
4. Tiền giữ lại còn `6.300.000 − 1.200.000 − 4.000.000 = 1.100.000` đồng. Nghĩa vụ thuần vẫn 5.100.000 đồng nên còn phải trả 4.000.000 đồng. Cần xử lý đảo thu và phần phân bổ liên quan, không xóa khoản phải thu để che chênh lệch.
5. Không. Phải xét phạm vi và quy tắc hiệu lực của phiên bản, điều khoản chuyển tiếp/hồi tố nếu có, cùng quyết định áp dụng. Nếu cần thay đổi đã có hiệu lực, tạo điều chỉnh có căn cứ và lịch sử; không dựng lại âm thầm chứng từ cũ.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được khoản phải thu, khoản thu, biên lai, phân bổ, điều chỉnh, đảo thu và hoàn tiền; từng biến động chỉ tính một lần.
- [ ] Mỗi khoản học phí/phí thi truy được đến đúng người học, học phần, lớp học phần, kỳ, lần đăng ký hoặc lần thi liên quan.
- [ ] Chính sách thu, giảm, sửa chứng từ và hoàn có cơ sở, phiên bản, phạm vi đối tượng và căn cứ chọn ngày hiệu lực.
- [ ] Mọi khoản xác nhận thu có bằng chứng từ kênh được cơ sở chấp nhận; ảnh chụp đơn phương không tự làm hết nợ.
- [ ] Thông báo lặp và tải lại biên lai không tăng tiền; hai giao dịch thật cùng số tiền vẫn được nhận diện riêng.
- [ ] Chứng từ sửa/thay thế dẫn đến bản gốc và chỉ rõ bản có hiệu lực; bản gốc không bị ghi đè hoặc xóa âm thầm.
- [ ] Điều chỉnh giảm không tự ghi hoàn; lệnh hoàn mới duyệt, chưa rõ kết quả, thất bại và đã chi được phân biệt.
- [ ] Phần tiền đã hoàn, bị đảo hoặc đang giữ riêng không được dùng lại; hai yêu cầu đồng thời không cùng tiêu một số dư.
- [ ] Phiên đối soát nối đủ dòng tiền, chứng từ và công nợ; quyết toán gộp và phí có bảng giải thích theo hợp đồng.
- [ ] Kiểm tra cả số dư từng nghĩa vụ/từng nguồn và tổng tài khoản; không bù chéo cơ sở, đồng tiền hoặc nguồn tài trợ bị hạn chế.
- [ ] Dấu vết có người thực hiện, thẩm quyền, ngày ghi nhận, ngày hiệu lực, quyết định và bằng chứng; mở lại đối soát giữ kết luận cũ.
- [ ] Người học/bên trả chỉ xem phần được phép; kết quả tài chính chuyển sang nghiệp vụ đào tạo kèm phạm vi, ngày chốt và ngoại lệ.

## Kết luận

Hồ sơ thanh toán đáng tin cậy phải trả lời được cả ba câu hỏi: **vì sao người học phải trả, tiền đã thực sự đi đâu, và bằng chứng nào giải thích từng thay đổi**. Biên lai ghi nhận thu, chứng từ điều chỉnh giải thích thay đổi đúng loại, còn đối soát kiểm tra các liên kết giữa dòng tiền, chứng từ và nghĩa vụ đào tạo.

Khi các liên kết đi đến đúng lần đăng ký hoặc lần thi, đúng cơ sở và đúng phiên bản chính sách, cơ sở có thể giải quyết nộp thừa, hoàn tiền, sai người học và khiếu nại mà không đánh mất lịch sử từ tuyển sinh đến tốt nghiệp.

## Tài liệu tham khảo

Các nguồn sau dùng để xác định khung chứng từ và quy chế, không biến các quy tắc giả định của bài thành yêu cầu pháp lý chung. Khi triển khai cần tra cứu hiệu lực, văn bản sửa đổi và chế độ áp dụng cho đúng loại cơ sở; quy chế thu/hoàn và mẫu chứng từ nội bộ phải được đơn vị có thẩm quyền xác nhận.

1. [Quốc hội, Luật Kế toán số 88/2015/QH13](https://vanban.chinhphu.vn/?docid=183198&lang=vi&pageid=27160). Tra cứu phần chứng từ kế toán, lập và lưu trữ chứng từ để đặt yêu cầu bằng chứng, lịch sử và bảo quản hồ sơ thu/chi; đọc cùng các sửa đổi áp dụng.
2. [Chính phủ, Nghị định số 123/2020/NĐ-CP về hóa đơn, chứng từ](https://chinhphu.vn/default.aspx?docid=201365&pageid=27160). Tra cứu loại chứng từ, phạm vi áp dụng và xử lý chứng từ; dùng để phân biệt tên gọi biên lai nghiệp vụ với hóa đơn/chứng từ thuộc chế độ pháp lý tương ứng.
3. [Chính phủ, Nghị định số 70/2025/NĐ-CP sửa đổi Nghị định 123/2020/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=213179&pageid=27160&typegroupid=4). Đối chiếu các nội dung sửa đổi về hóa đơn, chứng từ trước khi chốt quy trình sửa sai/thay thế; không chỉ đọc văn bản gốc.
4. [Bộ GDĐT, Thông tư số 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160). Tra cứu bối cảnh quản lý chương trình, học tập và quy chế cơ sở khi liên kết khoản phải thu với lần đăng ký/lần thi; không dùng văn bản này thay biểu phí hoặc quyết định hoàn riêng của cơ sở.
