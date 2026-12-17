# Phân tích nhật ký nộp để chọn bài cần giải lại mà không đọc lời giải mẫu

Giải lại một bài không phải là gõ lại đoạn mã từng được chấp nhận. Mục tiêu là tự khôi phục cách hiểu đề, lập luận đúng, chọn thuật toán phù hợp giới hạn và kiểm chứng được chương trình mới. Nhật ký nộp giúp chọn đúng khoảng trống cần luyện, thay vì chọn theo cảm giác hoặc số lần sai.

Bài này thuộc phần **Luyện đề theo mã bài**. Sau bài học, bạn cần tạo được ba thứ: một danh sách ngắn bài nên giải lại, bằng chứng cho thứ tự ưu tiên, và điều kiện cụ thể để kết thúc mỗi lượt. Không cần mở lời giải mẫu để làm các việc đó.

## 1. Nhật ký phải lưu bằng chứng, không chỉ lưu verdict

Verdict là kết quả hệ thống chấm trả về. Nó cho biết một lần nộp có vấn đề gì ở mức khái quát, không tự chỉ ra dòng mã sai hay kiến thức còn thiếu. Một dòng “WA, sửa xong” gần như không giúp lựa chọn lần luyện sau.

Mỗi lần thử nên có các nhóm thông tin sau:

| Nhóm | Nội dung cần ghi |
|---|---|
| Định danh | Mã đề, đường dẫn đề, thời điểm thử, phiên bản mã hoặc mã commit |
| Môi trường | Ngôn ngữ, phiên bản trình biên dịch hoặc trình thông dịch, lệnh biên dịch và chạy |
| Giới hạn | Giới hạn thời gian, bộ nhớ trên trang đề; không nhầm với số đo khi chạy |
| Kết quả | Verdict thực tế nếu đã nộp; nếu chưa nộp, ghi rõ “chưa có kết quả chấm” |
| Kiểm thử cục bộ | Tệp đầu vào, đầu ra mong đợi, đầu ra thực tế, cách xác định đáp án |
| Điểm sai đầu tiên | Chỉ số thao tác và số thứ tự dòng đáp án bị lệch, hoặc lỗi chạy đầu tiên |
| Chẩn đoán | Điều đã xác nhận, giả thuyết còn mở, thay đổi đã thử và tác dụng của nó |
| Hành động sau | Bài cần giải lại, ca cần bổ sung hoặc phép đo cần thực hiện |

Với truy vấn có cả cập nhật và xuất kết quả, số thứ tự thao tác khác số thứ tự đáp án. Ghi “sai ở truy vấn 3” mà không nói cách đếm sẽ gây khó khi tái hiện.

Tách hai loại câu trong nhật ký:

- **Quan sát:** “Đáp án thứ ba phải là 4, chương trình in 8.”
- **Giả thuyết:** “Có thể phép gán bị xử lý như phép cộng.”

Chỉ đổi giả thuyết thành nguyên nhân đã xác nhận sau khi lần theo trạng thái hoặc có kiểm tra phân biệt được nó với các nguyên nhân khác. Việc sửa một dòng rồi qua vài ca chưa đủ chứng minh chẩn đoán ban đầu đúng.

### Đọc verdict như một hướng điều tra

Tên và ý nghĩa chi tiết có thể khác giữa các hệ thống chấm; luôn đọc thông báo của hệ thống đang dùng.

| Dấu hiệu thường gặp | Chưa được kết luận ngay | Kiểm tra tiếp |
|---|---|---|
| CE: lỗi biên dịch | Thuật toán sai | Phiên bản ngôn ngữ, thông báo lỗi, cờ biên dịch |
| WA: sai đáp án | Chỉ thiếu một ca biên | Định dạng, quy ước chỉ số, phép toán, mô hình bài và bộ kiểm tra cục bộ |
| TLE: quá thời gian | Chỉ cần đổi ngôn ngữ | Độ phức tạp, vòng lặp không kết thúc, thời gian đọc và xử lý |
| RE: lỗi chạy | Chắc chắn do đệ quy | Chỉ số vượt biên, truy cập không hợp lệ, giới hạn ngăn xếp hoặc lỗi khác được báo |
| MLE: quá bộ nhớ | Mảng chính quá lớn | Tổng cấu trúc, bản sao, bộ đệm nhập và chi phí đối tượng |
| AC: được chấp nhận | Đã hiểu và có thể tự giải lại | Tự lập luận, tự cài từ đầu, kiểm tra lại các ca từng làm sai |

Nếu hệ thống chỉ báo “sai test 8”, bạn chưa biết nội dung test đó. Không viết một ca tự đoán vào nhật ký như thể đó là dữ liệu ẩn đã biết.

## 2. Gom theo bài và nguyên nhân, không xếp hạng theo số lần nộp

Mười lần nộp lỗi cú pháp liên tiếp không nhất thiết cho thấy thiếu kiến thức nhiều hơn một lần nộp sai mô hình thuật toán. Tỷ lệ AC cũng dễ gây hiểu nhầm khi độ khó và cách luyện khác nhau.

Trước khi chọn bài, thực hiện ba bước:

1. **Gom các phiên bản của cùng mã đề.** Giữ lịch sử, nhưng nhìn được lần thử mới nhất và lỗi đầu tiên có ý nghĩa.
2. **Gom các lần sai chung nguyên nhân.** Ví dụ, một lỗi tràn số được thử lại năm lần vẫn là một lỗ hổng đang mở, không phải năm lỗ hổng độc lập.
3. **Phân biệt sửa chương trình với sửa công cụ kiểm thử.** Một bộ so sánh đầu ra sai không chứng minh lời giải sai.

Đặc biệt, không so sánh tốc độ C++ và Python từ hai đầu vào ngẫu nhiên khác nhau. Muốn kết luận về thời gian hoặc bộ nhớ, cần cùng dữ liệu, quy mô, môi trường được ghi rõ và cách đo phù hợp. Số đo của máy cục bộ cũng không thay thế số đo của hệ thống chấm.

## 3. Chọn bài bằng một thứ tự ưu tiên có thể giải thích

Trước mỗi buổi, chọn một mục tiêu nhỏ, chẳng hạn “cài đặt đúng các cập nhật động” hoặc “không để phép cộng trung gian tràn số”. Sau đó đặt từng bài vào một trong ba nhóm:

### Nhóm A: Cần xử lý sớm

- Còn ca sai tái hiện được nhưng chưa hiểu nguyên nhân.
- Đã sửa bằng thử ngẫu nhiên nhiều thay đổi, chưa giải thích được vì sao đúng.
- Một lỗi nền tảng lặp lại ở các bài khác nhau.
- Không thể tự nêu bất biến, công thức hoặc độ phức tạp của lời giải từng AC.

### Nhóm B: Cần kiểm chứng khả năng tự làm

- Đã hiểu nguyên nhân và có bản sửa, nhưng chưa cài lại độc lập.
- Làm được khi nhìn mã cũ, chưa làm được từ đề bài.
- Đã từng đọc lời giải, chưa kiểm chứng mình có thể tự xây dựng lại lập luận.

### Nhóm C: Có thể tạm hoãn

- Tự giải lại được, có lập luận và qua các ca hồi quy.
- Lỗi chỉ thuộc môi trường đã được xử lý và ghi lại rõ.
- Chưa liên quan mục tiêu hiện tại, trong khi một bài khác cho cùng kỹ năng nhưng có bằng chứng thiếu hụt rõ hơn.

Trong cùng một nhóm, ưu tiên bài liên quan mục tiêu buổi học và lỗi có tác động rộng hơn. Chỉ chọn **một bài chính**, kèm một bài dự phòng nếu cần. Không biến danh sách dài thành nghĩa vụ phải giải lại toàn bộ.

Một quyết định tốt có dạng:

> Chọn bài X vì còn lỗi Y được tái hiện bằng ca Z. Lượt này kết thúc khi tôi tự cài lại, giải thích được bất biến và vượt qua bộ kiểm thử đã xác định.

Nếu chưa biết mình còn thiếu gì, hành động đầu tiên có thể là tái hiện và phân loại, chưa phải viết lại lời giải tối ưu.

## 4. Ví dụ: đọc ba ghi chép để chọn một bài

Các ghi chép dưới đây là **tình huống minh họa**, không phải kết quả chấm thực tế đã được thu thập. Các ca số và lưới dùng cho kiểm tra cục bộ.

| Bài | Bằng chứng trong nhật ký minh họa | Nhận định và bước tiếp |
|---|---|---|
| CSES 1646 | Với ba phần tử đầu đều bằng 1000000000, tổng đoạn 1..3 phải là 3000000000; có phiên bản tính sai khi dùng kiểu nhỏ | Kiểm tra kiểu của cả phép cộng trung gian, không chỉ biến nhận kết quả; cần tự kiểm chứng lại bản sửa |
| CSES 1648 | Tổng sau một lần gán đúng, nhưng sau khi gán cùng giá trị lần nữa thì lệch; chưa lần theo được trạng thái sai | Có lỗ hổng cập nhật đang mở; chọn làm bài chính nếu buổi này luyện truy vấn động |
| CSES 1193 | Lời giải in DDRR, bộ kiểm tra chỉ so với RRDD trên lưới được nêu dưới đây | Chưa có bằng chứng thuật toán sai; sửa cách kiểm tra đường đi trước khi quyết định giải lại |

Lưới của dòng cuối là:

```text
A..
.#.
..B
```

Cả `RRDD` và `DDRR` đều đi từ A đến B trong 4 bước, không qua tường. Với ví dụ này, không thể kết luận sai chỉ vì chuỗi khác nhau. Bộ kiểm tra cần xét bước đi hợp lệ, không vượt biên, không xuyên tường, đến đúng đích, và có độ dài ngắn nhất. Với lưới nhỏ, có thể dùng một phép BFS độc lập để xác định độ dài tối ưu.

Giả sử mục tiêu là cập nhật động, chọn **CSES 1648**. Bài 1646 vẫn nằm trong danh sách kiểm chứng kiểu số. Bài 1193 tạo một việc riêng là sửa bộ kiểm tra, không được tự gắn nhãn “sai BFS”.

### Đề kiểm tra cục bộ cho lượt giải lại CSES 1648

Có mảng đánh số từ 1. Hai dạng thao tác:

- `1 k u`: gán phần tử ở vị trí `k` bằng `u`.
- `2 a b`: in tổng từ vị trí `a` đến `b`, tính cả hai đầu.

Dòng đầu là số phần tử và số thao tác, dòng tiếp theo là mảng ban đầu. Dùng ca sau để đọc lại nhật ký và kiểm chứng bản cài mới:

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Đây là dữ liệu học tập, không thay thế đề chính thức. Trước khi giải để nộp, đọc định dạng, các giới hạn và yêu cầu trên [trang CSES 1648](https://cses.fi/problemset/task/1648). Bài học này không yêu cầu nộp lên hệ thống chấm.

### Phần tự đối chiếu của ca trên

```text
3000000000
2000000004
4
17
```

- Thao tác 1 xuất tổng ba phần tử đầu.
- Thao tác 2 thay phần tử thứ hai bằng 4; thao tác 3 xuất tổng mới.
- Thao tác 4 lặp lại đúng phép gán đó. Tổng và mọi phần tử phải giữ nguyên.
- Thao tác 5 chỉ hỏi phần tử thứ hai, nên đáp án thứ ba là 4.
- Thao tác 6 đổi phần tử cuối thành 10; thao tác 7 hỏi hai phần tử cuối, được 17.

Nếu đáp án thứ ba lệch, hãy ghi cả **thao tác số 5** và **đáp án số 3**. Điều này khoanh vùng nơi quan sát lỗi, chưa chứng minh lỗi phát sinh đúng ở thao tác 5. Trạng thái có thể đã bị làm sai từ thao tác 4 hoặc trước đó.

## 5. Một lượt giải lại không dùng lời giải mẫu

### Bước 1: Khôi phục bài toán trước khi xem mã cũ

Chỉ mở đề và nhật ký về dữ kiện lỗi. Tạm không mở mã cũ, ghi chú lời giải hoặc lời giải mẫu.

Viết ngắn gọn:

- Đầu vào, đầu ra và ý nghĩa từng thao tác.
- Quy ước chỉ số, đoạn có tính hai đầu không.
- Giới hạn chính thức và độ phức tạp có thể chấp nhận.
- Đại lượng lớn nhất cần lưu, gồm cả giá trị trung gian.
- Tính chất phải đúng sau từng cập nhật.

Với bài cập nhật bằng phép gán, “gán cùng giá trị hai lần không làm trạng thái đổi thêm” là một tính chất cần kiểm tra. Nó chưa chỉ định cấu trúc dữ liệu phải dùng.

### Bước 2: Lập một bản đối chứng đơn giản

Bản đối chứng ưu tiên dễ kiểm tra: lưu mảng, thực hiện phép gán trực tiếp, tính tổng bằng cách duyệt đoạn. Chỉ dùng bản này trên dữ liệu nhỏ.

Bản tối ưu và bản đối chứng phải đọc **cùng đầu vào**, nhưng không nên dùng chung hàm xử lý có nguy cơ sai. Nếu hai bản dùng cùng công thức sai, chúng có thể đồng ý với nhau mà vẫn sai. Vì vậy vẫn cần ca tính tay và các tính chất như phép gán lặp không đổi kết quả.

Chưa chắc chọn cấu trúc nào? Trước hết chứng minh bản chậm đúng rồi dùng ràng buộc để xác định phần cần tối ưu. Không biến việc nhớ tên Fenwick thành thay thế cho lập luận.

### Bước 3: Viết bản mới, kiểm tra lỗi cũ trước

Bắt đầu từ tệp mới trong buổi luyện của bạn, không sao chép mã cũ. Chạy ca đã làm lộ lỗi đầu tiên, rồi mới mở rộng.

Đối với tình huống trên, cần ít nhất:

- Truy vấn một phần tử và toàn mảng.
- Gán tại đầu hoặc cuối mảng.
- Gán lại giá trị hiện tại.
- Gán một vị trí nhiều lần rồi truy vấn đoạn chứa nó.
- Tổng lớn hơn giới hạn số nguyên có dấu 32 bit.
- Nhiều bộ chạy liên tiếp để phát hiện dữ liệu trạng thái còn sót nếu chương trình hoặc bộ kiểm thử hỗ trợ chạy nhiều bộ.

Trong C++, một biến nhận kiểu lớn không cứu được biểu thức đã tràn ở kiểu nhỏ trước khi gán. Trong Python, số nguyên không có giới hạn cố định 32 bit như vậy, nhưng vẫn cần xét chi phí thời gian và bộ nhớ. Không dùng sự khác biệt ngôn ngữ để bỏ qua việc phân tích cận giá trị.

### Bước 4: Kiểm thử đối chiếu và lưu đầu vào thật

Tách bộ sinh khỏi hai lời giải. Có thể dùng kế hoạch luyện sau cho nhánh truy vấn động:

- Seed 17.
- Sinh 100 bộ nhỏ.
- Mỗi bộ có từ 1 đến 30 phần tử và 60 thao tác.
- Chỉ sinh vị trí và đoạn hợp lệ; lựa chọn miền giá trị được ghi rõ, nằm trong giới hạn đề.
- Chủ động chèn phép gán lặp và truy vấn một phần tử, vì ngẫu nhiên thuần túy có thể bỏ sót chúng.

Lưu chính các tệp đầu vào đã sinh để lời giải C++ và Python đọc cùng dữ liệu. Chỉ lưu seed chưa đủ: khi đổi thư viện, phiên bản hoặc thứ tự gọi bộ sinh, dữ liệu có thể khác.

Khi có lệch:

1. Giữ nguyên đầu vào gốc cùng hai đầu ra.
2. Tìm đáp án lệch đầu tiên và ánh xạ về thao tác tương ứng.
3. Rút gọn trên một bản sao, giữ lại điều kiện “vẫn lệch”.
4. Kiểm tra ca rút gọn còn hợp lệ.
5. Lần theo trạng thái để xác nhận nguyên nhân rồi mới sửa.

Không xóa tất cả cập nhật trước một truy vấn chỉ vì chúng không in gì. Một cập nhật trước đó có thể chính là nguyên nhân của lỗi đang quan sát.

### Bước 5: Kiểm chứng hiệu năng riêng

Sau khi qua kiểm tra đúng đắn trên dữ liệu nhỏ, thử dữ liệu lớn trong giới hạn. Ghi riêng thời gian đọc, thời gian xử lý và bộ nhớ tối đa nếu công cụ cho phép đo.

Giữ đơn vị đo và cách đo trong nhật ký. Nếu chỉ đo được tổng thời gian thì ghi “tổng”, không tự chia thành thời gian đọc và xử lý. Không gọi một phép đo đơn lẻ là bảo đảm sẽ qua giới hạn trên máy chấm.

### Bước 6: Chỉ dùng mã cũ để đối chiếu sau lượt tự làm

Sau khi đã có lập luận và bản cài độc lập, có thể xem mã cũ của chính mình để hiểu khác biệt. Ghi rõ nếu đã nhận gợi ý hoặc xem lại một đoạn mã. Một bản “làm lại” có trợ giúp vẫn có giá trị chẩn đoán, nhưng chưa là bằng chứng tự giải độc lập.

Khi bị kẹt, đổi câu hỏi thay vì mở lời giải mẫu ngay: ca nhỏ nhất nào phân biệt hai cách hiểu, phần nào chưa có bất biến, bản chậm đang tốn ở đâu? Nếu hết thời gian, kết thúc bằng một câu hỏi chưa giải quyết và ca tái hiện cụ thể. Không ghi “đã hiểu” chỉ để đóng nhật ký.

## 6. Điều kiện đóng một mục trong danh sách giải lại

Có thể coi lượt luyện đạt mục tiêu khi bạn tự làm được cả bốn việc:

1. Giải thích vì sao thuật toán đúng, gồm các trường hợp biên quan trọng.
2. Phân tích thời gian, bộ nhớ và cận giá trị theo giới hạn đề.
3. Cài lại không dựa vào mã cũ, vượt qua ca lỗi cũ và bộ đối chiếu.
4. Nêu được lỗi đầu tiên, nguyên nhân đã xác nhận và ca hồi quy ngăn lỗi đó quay lại.

Nếu có kết quả chấm thực tế, ghi thêm verdict và phiên bản mã tương ứng. Nếu chưa nộp, giữ đúng dòng “chưa có kết quả chấm”. Qua 100 bộ nhỏ không được ghi thành AC.

Một mục nhật ký sau buổi có thể dùng mẫu:

```text
Mã đề:
Mục tiêu của lượt giải lại:
Nguồn trợ giúp đã dùng:
Ca lỗi cũ và vị trí sai đầu tiên:
Nguyên nhân đã xác nhận / giả thuyết còn mở:
Lập luận và độ phức tạp:
Kiểm tra cục bộ thực sự đã chạy:
Môi trường, lệnh chạy, số đo nếu có:
Kết quả chấm thực tế, hoặc "chưa có":
Trạng thái: đạt mục tiêu / còn mở
Lần sau cần kiểm tra:
```

Chỉ điền những việc đã thực hiện. Khi chọn buổi tiếp theo, xem “còn mở” trước, sau đó mới chọn một bài đã đạt để kiểm chứng khả năng tự khôi phục sau một khoảng nghỉ. Không cần giải lại liên tục một bài chỉ vì nó nằm đầu danh sách.

## 7. Bài tập đọc nhật ký

### Dữ kiện

Bạn có một buổi luyện ngắn với mục tiêu sửa cách kiểm tra tính đúng. Nhật ký có ba dòng:

1. **CSES 1193:** Với lưới `A..`, `.#.`, `..B`, chương trình in `DDRR`; bộ so sánh yêu cầu đúng chuỗi `RRDD` và báo khác.
2. **Codeforces 4A:** Chỉ thử riêng 4 và 7, được YES và NO. Chưa thử 2. Người viết đang dùng điều kiện “số chẵn”.
3. **CSES 1646:** Đã sửa kiểu tổng nhưng chưa kiểm tra lại phép cộng trung gian. Chưa có kết quả chấm mới.

Hãy ghi:

- Dòng nào chưa đủ bằng chứng kết luận lời giải sai?
- Hành động đầu tiên phù hợp mục tiêu buổi này là gì?
- Ca nhỏ nào làm rõ vấn đề ở dòng 2?
- Dòng 3 cần ghi trạng thái gì để không biến một bản sửa chưa kiểm tra thành thành công?

### Tự đối chiếu

- Dòng 1 chưa chứng minh lời giải sai: cả hai đường đều hợp lệ và ngắn nhất trên lưới đã cho. Trước hết sửa bộ kiểm tra để xét tính hợp lệ và độ dài tối ưu, thay vì chỉ so chuỗi.
- Dòng 2 cần thử **2**, đáp án là **NO**. Điều kiện chỉ xét chẵn sẽ trả YES nên không đủ. Nếu hiểu việc chia thành hai phần nguyên dương đều chẵn, hai phần nhỏ nhất là 2 và 2; tổng 2 không thể đáp ứng. Đây là phản ví dụ nhỏ nhất cho điều kiện chỉ xét chẵn trong miền trọng lượng nguyên dương.
- Dòng 3 vẫn là “còn mở: chưa kiểm chứng bản sửa; chưa có kết quả chấm mới”. Cần kiểm tra kiểu biểu thức và thử tổng 3000000000, cùng các ca biên liên quan.

## 8. Tự kiểm tra trước khi chọn bài

- Tôi đang chọn một lỗ hổng kỹ năng hay chỉ chọn mã đề quen mắt?
- Tôi có tách kết quả chấm thực tế khỏi kiểm tra cục bộ không?
- Bằng chứng là dữ liệu đã lưu hay chỉ là trí nhớ về một lần sai?
- Tôi đã kiểm tra bộ đối chiếu, nhất là bài có nhiều đầu ra hợp lệ chưa?
- Tôi biết chính xác điều gì cần tự làm để coi lượt giải lại là đạt chưa?

Nhật ký tốt không cần dài. Nó cần đủ bằng chứng để quyết định **bài nào đáng làm tiếp, vì sao và làm đến đâu thì dừng**, mà không phải mở lời giải mẫu.
