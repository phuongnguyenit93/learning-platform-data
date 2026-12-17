# Thiết lập mục tiêu học tập theo năng lực hiện tại

Một mục tiêu luyện lập trình thi đấu có ích phải chỉ ra được bạn đang vướng ở đâu, năng lực nào cần cải thiện và bằng chứng nào sẽ cho thấy sự tiến bộ. “Giải nhiều bài hơn” có thể là một mong muốn, nhưng chưa đủ để quyết định nên làm gì trong buổi học tiếp theo.

Trong module này, năng lực cần phát triển trải từ đọc ràng buộc, chọn thuật toán và cài đặt đến tự tạo ca kiểm thử, đọc kết quả chấm và sửa lỗi. Bạn có thể mạnh ở một khâu nhưng còn yếu ở khâu khác. Vì vậy, nên đặt mục tiêu từ những gì đã quan sát được khi giải bài, thay vì chỉ dựa trên số bài đã làm hoặc thứ hạng.

## 1. Xác định “năng lực hiện tại” bằng hành vi quan sát được

Nhận xét “tôi yếu thuật toán” quá rộng để dẫn tới một hành động cụ thể. Hãy thay bằng một mô tả có thể kiểm tra:

- Tôi diễn đạt lại đúng yêu cầu, nhưng không biết hướng `O(n²)` có phù hợp với ràng buộc hay không.
- Tôi nghĩ được cách giải, nhưng thường sai khi chuyển từ chỉ số trong đề sang chỉ số mảng.
- Tôi viết được mã chạy qua ví dụ, nhưng chưa tự tạo được ca làm lộ lỗi.
- Tôi hiểu lời giải sau khi đọc, nhưng chưa tự triển khai lại nếu đóng tài liệu.

Các mô tả này hướng tới những bài tập khác nhau. Người chưa kiểm soát được vòng lặp và mảng cần nhiệm vụ khác với người đã cài đặt tốt nhưng chưa biết chứng minh một chiến lược tham lam.

### Bản đồ năng lực dùng khi tự đánh giá

| Khâu | Bằng chứng có thể quan sát |
|---|---|
| Hiểu đề và mô hình hóa | Nêu được đầu vào, đầu ra, điều kiện hợp lệ; phân biệt các từ như “liên tiếp”, “đúng k”, “không quá k” |
| Chọn thuật toán và lập luận | Mô tả được các bước giải; giải thích vì sao không bỏ sót đáp án hoặc vì sao một lựa chọn luôn đúng |
| Đánh giá tài nguyên | Ước lượng thời gian, bộ nhớ và độ lớn giá trị trung gian từ ràng buộc |
| Cài đặt | Chuyển ý tưởng thành mã đọc/ghi đúng, kiểm soát chỉ số và kiểu dữ liệu |
| Kiểm thử và sửa lỗi | Tạo ca có mục đích, tìm phản ví dụ, đọc phản hồi chấm và kiểm tra một giả thuyết lỗi |
| Giải thích và vận dụng lại | Tự viết lại sau một khoảng nghỉ; nhận ra khi nào ý tưởng áp dụng được ở bài khác |

Đây là công cụ theo dõi việc học, không phải thang xếp hạng chuẩn hóa. Không nên cộng vài điểm tự chấm rồi kết luận bạn thuộc một trình độ cố định.

## 2. Thực hiện một buổi đánh giá đầu vào nhỏ

Dành một buổi vừa với lịch hiện tại, chẳng hạn 45–60 phút, để quan sát cách bạn giải bài. Mốc thời gian này là gợi ý tổ chức, không phải giới hạn để đánh giá một người là giỏi hay yếu.

Chọn một bài cơ bản và một bài có thêm yêu cầu phân tích. Nếu chưa làm được bài đầu, bạn vẫn có dữ liệu hữu ích để chọn mục tiêu; không cần cố hoàn thành cả hai bằng mọi cách.

### Bài A: giá trị lớn nhất

Cho `n` số nguyên. In giá trị lớn nhất trong dãy.

- `1 ≤ n ≤ 200 000`.
- `−10⁹ ≤ a[i] ≤ 10⁹`.
- Đầu vào: dòng đầu chứa `n`; dòng sau chứa `n` số nguyên.
- Đầu ra: một số nguyên là giá trị lớn nhất.

Ví dụ:

```text
Đầu vào
3
-8 -3 -5

Đầu ra
-3
```

Trước khi viết mã, ghi lại:

1. Vì sao đáp án của ví dụ là `−3`?
2. Bạn sẽ khởi tạo giá trị tốt nhất như thế nào?
3. Thuật toán thực hiện bao nhiêu lượt xem phần tử?
4. Có cần lưu toàn bộ dãy không?
5. Hai ca kiểm thử ngoài ví dụ sẽ kiểm tra nguy cơ nào?

Bài này giúp quan sát việc đọc dữ liệu, khởi tạo, lặp, xử lý số âm và kiểm thử. Làm được nó chưa đồng nghĩa đã nắm mọi dạng bài cơ bản; không làm được một lần cũng chưa đủ kết luận bạn thiếu mọi kỹ năng ấy.

### Bài B: nhiều truy vấn tổng đoạn

Cho một dãy `n` số nguyên và `q` truy vấn. Mỗi truy vấn gồm `l, r`; hãy in tổng các phần tử từ vị trí `l` đến `r`, tính cả hai đầu.

- `1 ≤ n, q ≤ 200 000`.
- `−10⁹ ≤ a[i] ≤ 10⁹`.
- `1 ≤ l ≤ r ≤ n`.
- Vị trí trong đề được đánh số từ `1`.
- Đầu vào: dòng đầu chứa `n q`; dòng sau chứa dãy; tiếp theo là `q` dòng truy vấn.
- Đầu ra: `q` dòng, mỗi dòng là một tổng tương ứng.

Ví dụ:

```text
Đầu vào
5 3
2 -1 4 -2 3
1 3
2 5
4 4

Đầu ra
5
4
-2
```

Với bài B, trước hết hãy mô tả một cách giải dễ hiểu, rồi ước lượng chi phí khi mỗi truy vấn phải cộng lại từng phần tử. Nếu chưa biết cách cải thiện, ghi đúng điểm đang vướng. Việc nhận ra chi phí quá lớn đã là một bằng chứng về khả năng phân tích.

### Ghi nhận quá trình, không chỉ kết quả

Trong buổi này, ghi những sự kiện chính:

- Mất bao lâu để hiểu đề và bắt đầu một hướng giải?
- Có đọc sót điều kiện nào không?
- Bạn tự tìm được hướng giải hay cần loại gợi ý nào?
- Trước khi chạy, đã có những ca kiểm thử nào?
- Nếu chương trình sai, bạn tạo giả thuyết lỗi hay sửa thử nhiều chỗ?
- Sau khi hoàn thành, bạn giải thích được độ phức tạp không?

Không cần đo từng phút quá chính xác. Mục đích là tìm nút thắt, không biến buổi học thành một bài kiểm tra áp lực.

## 3. Ghi rõ mức hỗ trợ đã dùng

Hai lần nộp đều được chấp nhận có thể phản ánh mức độ tự chủ khác nhau. Một người tự tìm hướng giải; một người đã xem mã hoàn chỉnh. Cả hai đều có thể học được, nhưng bằng chứng về khả năng giải độc lập không giống nhau.

Có thể dùng các ký hiệu đơn giản sau trong nhật ký:

| Ký hiệu | Mức hỗ trợ |
|---|---|
| H0 | Không xem gợi ý hoặc lời giải của bài; tự giải bằng kiến thức đang có |
| H1 | Xem một gợi ý định hướng, chẳng hạn tên kỹ thuật hoặc một quan sát |
| H2 | Xem mô tả thuật toán hoặc mã giả chi tiết |
| H3 | Xem mã nguồn lời giải hoặc dựa trực tiếp vào mã hoàn chỉnh |

Đây là quy ước ghi chép của bài học, không phải chuẩn chung của các hệ thống thi. Nếu tra cứu tài liệu cú pháp hoặc dùng một công cụ khác, ghi thêm việc đó khi nó ảnh hưởng đến điều bạn đang đo.

Ví dụ, mục tiêu học thuật toán có thể vẫn cho phép tra cú pháp thư viện; mục tiêu tự cài đặt thao tác mảng có thể cần một lần thử không tra cứu. Cần quy định từ đầu để việc tự đánh giá có cùng ý nghĩa qua các buổi.

Khi đã xem H2 hoặc H3, hãy xem lần làm đó là học có hướng dẫn. Một lần kiểm tra sau, khi đóng tài liệu và tự giải lại hoặc giải một biến thể mới, sẽ cung cấp bằng chứng khác về mức độ làm chủ.

## 4. Tìm một nút thắt ưu tiên

Sau buổi đầu, chọn vấn đề làm bạn mất nhiều tiến triển nhất hoặc lặp lại nhiều nhất. Không cần biến mọi điểm yếu thành mục tiêu cùng lúc.

| Quan sát | Mục tiêu phù hợp gần nhất | Bài tập nên ưu tiên |
|---|---|---|
| Chưa viết được vòng lặp đọc `n` phần tử | Cài đặt thao tác cơ bản với dữ liệu | Bài ngắn về đếm, tổng, cực trị và mảng |
| Thường giải nhầm yêu cầu | Chuyển đề thành mô hình chính xác | Diễn đạt lại đề, tự tạo ví dụ phân biệt hai cách hiểu |
| Có lời giải đúng nhưng quá chậm | Ước lượng chi phí và chọn cấu trúc phù hợp | So sánh lời giải trực tiếp với cách tránh tính lặp |
| Ý tưởng đúng nhưng sai chỉ số | Kiểm soát biên và trạng thái biến | Mô phỏng ca nhỏ, vẽ chỉ số, kiểm thử các đoạn ở đầu và cuối |
| Chỉ chạy ví dụ mẫu | Thiết kế kiểm thử có mục đích | Tạo ca nhỏ nhất, ca biên và phản ví dụ cho một lỗi giả định |
| Hiểu khi xem lời giải nhưng quên nhanh | Tự triển khai và vận dụng lại | Viết lại sau khoảng nghỉ, giải bài tương tự nhưng đổi điều kiện |

Một người có thể xuất hiện ở nhiều dòng. Hãy chọn một ưu tiên chính và, nếu cần, một thói quen hỗ trợ. Ví dụ: ưu tiên phân tích độ phức tạp, kết hợp ghi ba ca kiểm thử trước khi nộp.

Không cần “học xong toàn bộ lý thuyết” mới được giải bài. Một lượng kiến thức nhỏ được áp dụng, giải thích và kiểm tra nhiều lần có thể cung cấp nền tảng để học phần tiếp theo.

## 5. Chuyển mong muốn thành mục tiêu kiểm chứng được

Một mục tiêu đủ rõ nên trả lời năm câu hỏi:

1. **Năng lực nào?** Bạn muốn tự làm được hành động gì?
2. **Trong phạm vi nào?** Chủ đề và độ khó nào đang phù hợp?
3. **Bằng chứng nào?** Sản phẩm hoặc hành vi nào chứng minh kết quả?
4. **Với mức hỗ trợ nào?** Tự giải, được xem gợi ý hay được tra cứu gì?
5. **Khi nào xem lại?** Đánh giá ở cuối tuần, cuối hai tuần hay sau một số buổi?

Mẫu viết:

> Trong [khoảng thời gian], tôi sẽ tự [hành động] trên [nhóm bài], với [mức hỗ trợ]. Tôi kiểm tra kết quả bằng [bằng chứng] và xem lại kế hoạch vào [mốc].

### Ví dụ 1: đang vướng cài đặt cơ bản

> Trong hai tuần, tôi sẽ tự cài đặt các bài duyệt dãy để tính tổng, đếm hoặc tìm cực trị. Ở buổi cuối, tôi giải hai bài chưa làm trước đó, không xem lời giải; có thể tra cú pháp nhưng phải ghi lại. Mỗi bài cần đọc/ghi đúng, giải thích được cách khởi tạo và vượt qua các ca số âm, một phần tử, cùng giá trị biên phù hợp với đề.

Hai bài kiểm tra là một lượng công việc được chọn cho kế hoạch này, không phải ngưỡng chung để công nhận một trình độ.

### Ví dụ 2: cài đặt được nhưng chưa kiểm soát tài nguyên

> Trong hai tuần, trước khi viết mã cho mỗi bài luyện, tôi sẽ ghi độ phức tạp thời gian, bộ nhớ và kiểu số cần dùng. Tôi áp dụng vào bài tổng tiền tố và truy vấn tổng đoạn. Ở cuối giai đoạn, tôi giải một bài biến thể chưa gặp, tự giải thích vì sao lời giải xử lý từng truy vấn bằng cách duyệt lại đoạn không phù hợp với ràng buộc lớn.

### Ví dụ 3: thường xuyên nhận sai đáp án ở ca biên

> Trong sáu buổi luyện tiếp theo, tôi sẽ tạo ít nhất ba ca kiểm thử có mục đích trước lần nộp đầu, ghi nguy cơ của từng ca. Khi sai, tôi tìm một đầu vào tái hiện lỗi và mô tả nguyên nhân trước khi sửa. Cuối giai đoạn, tôi xem lại các lỗi đã ghi để kiểm tra lỗi nào còn lặp lại.

Số ca không phải mục đích cuối. Nếu ba ca đều giống nhau về bản chất, thói quen kiểm thử vẫn chưa được cải thiện. Bằng chứng quan trọng là bạn giải thích được chúng kiểm tra những rủi ro khác nhau.

## 6. Phân biệt kết quả học và khối lượng luyện tập

| Loại chỉ dấu | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Kết quả năng lực | Tự giải thích được công thức, giải một bài mới, tìm được phản ví dụ | Kiểm tra mục tiêu học có đạt không |
| Hoạt động luyện tập | Học ba buổi, giải bốn bài, dành hai giờ | Bố trí thời gian và duy trì nhịp học |
| Phản hồi bên ngoài | Kết quả chấm, điểm số hoặc thứ hạng | Cung cấp thêm dữ liệu, cần đọc trong bối cảnh |

“Giải 20 bài” chỉ đo lượng hoạt động nếu không biết bạn đã hiểu gì và dùng bao nhiêu hỗ trợ. Ngược lại, mục tiêu chỉ nói “hiểu kỹ” mà không gắn với hành động cũng khó kiểm tra.

Một kế hoạch tốt thường kết hợp cả hai: số buổi đủ thực tế để thực hiện và một nhiệm vụ cuối giai đoạn cho thấy năng lực đã thay đổi.

Thứ hạng chịu ảnh hưởng của bộ đề, đối thủ, thể thức và nhiều điều kiện khác. Có thể theo dõi nó nếu phù hợp, nhưng một biến động ngắn hạn chưa đủ xác định nguyên nhân tiến bộ hay chững lại.

## 7. Ví dụ kế hoạch hai tuần theo một nút thắt cụ thể

### Hồ sơ đầu vào

Mai đã làm được bài A. Với bài B, Mai cộng lại từng đoạn và dự đoán chương trình sẽ chạy nhanh vì mỗi vòng lặp chỉ có một phép cộng. Mai cũng dùng số nguyên có dấu 32 bit cho tổng và chỉ thử ví dụ mẫu.

Bằng chứng cho thấy cần ưu tiên **phân tích tổng chi phí và miền giá trị**, kết hợp kiểm thử có mục đích. Chưa cần đặt mục tiêu học thêm nhiều cấu trúc dữ liệu cùng lúc.

### Điều kiện thời gian

Mai có thể học bốn buổi, mỗi buổi khoảng 45 phút trong hai tuần. Một cách tổ chức minh họa:

| Buổi | Việc chính | Sản phẩm để kiểm tra |
|---|---|---|
| 1 | Phân tích lời giải duyệt lại từng đoạn; thử dữ liệu nhỏ và ước lượng trường hợp lớn | Một đoạn giải thích chi phí theo `n, q`; nhận diện trường hợp có quy mô `nq` |
| 2 | Học tổng tiền tố, tự suy ra cách lấy tổng đoạn và cài đặt | Mã chạy được; giải thích công thức và kiểu số; các ca `l = 1`, `l = r`, `r = n` |
| 3 | Đóng lời giải, viết lại hoặc giải một bài cùng ý tưởng nhưng đổi dữ kiện | Ghi mức hỗ trợ; so sánh lời giải nhanh với cách cộng trực tiếp trên dữ liệu nhỏ |
| 4 | Làm một bài chưa gặp trong phạm vi đã học, rồi xem lại kế hoạch | Lời giải có phân tích thời gian, bộ nhớ, kiểm thử và phần giải thích bằng lời |

Đây là một lịch minh họa, không phải cam kết rằng mọi người đều cần đúng bốn buổi. Nếu buổi 2 cho thấy Mai còn khó với chỉ số mảng, buổi tiếp theo có thể chuyển sang củng cố chỉ số thay vì cố bám lịch.

### Cấu trúc một buổi học

Một buổi 45 phút có thể chia thành khoảng 5 phút nhớ lại kiến thức, 25 phút giải bài, 10 phút kiểm thử hoặc điều tra lỗi và 5 phút ghi nhận. Có thể điều chỉnh theo nhiệm vụ. Nếu đang gặp một phản ví dụ quan trọng, ưu tiên hiểu lỗi thay vì dừng đúng từng mốc phút.

## 8. Nhật ký ngắn giúp mục tiêu không bị trôi

Không cần ghi lại mọi câu lệnh đã viết. Một bản ghi ngắn có thể đủ:

```text
Bài/chủ đề:
Mục tiêu của buổi:
Mức hỗ trợ đã dùng:
Ý tưởng và chi phí dự kiến:
Ca kiểm thử tự tạo, kèm mục đích:
Kết quả chấm hoặc kết quả chạy:
Lỗi chính và nguyên nhân đã xác định:
Điều có thể tự làm sau buổi này:
Việc cần thử ở buổi sau:
```

Ví dụ một ghi nhận có ích:

> Tôi dùng tổng tiền tố đúng ý tưởng nhưng tính tổng đoạn bằng `p[r] - p[l]`, nên bỏ mất phần tử ở vị trí `l`. Ca `l = r` làm lộ lỗi. Tôi sửa thành `p[r] - p[l - 1]` và chạy lại cả truy vấn bắt đầu ở vị trí 1.

Ghi “sai linh tinh, lần sau cẩn thận hơn” không chỉ rõ điều gì cần thay đổi. Mô tả cụ thể giúp biến một lần sửa lỗi thành kinh nghiệm có thể dùng lại.

## 9. Điều chỉnh mục tiêu sau một giai đoạn

Ở mốc xem lại, dùng bài chưa gặp hoặc biến thể vừa sức để kiểm tra mức độ vận dụng. Chỉ làm lại đúng bài cũ ngay sau khi xem lời giải có thể phản ánh khả năng nhớ hơn là khả năng tự giải.

### Khi nhiệm vụ quá khó

Dấu hiệu có thể là liên tục không hiểu dữ liệu vào, phải xem mã hoàn chỉnh ngay từ đầu hoặc không giải thích được bước đầu tiên. Hãy chia nhỏ mục tiêu:

- Tách bài tổng đoạn thành tính tổng tích lũy, rồi mới xử lý truy vấn.
- Dùng dữ liệu nhỏ để hiểu phép cập nhật trước khi xét giới hạn lớn.
- Học một kỹ năng nền đang thiếu, như chỉ số mảng hoặc vòng lặp.

Chia nhỏ không có nghĩa là bỏ mục tiêu dài hạn. Nó làm rõ bước tiếp theo có thể thực hiện.

### Khi nhiệm vụ quá dễ

Nếu đã giải độc lập nhiều nhiệm vụ tương tự và giải thích được lý do, tăng độ khó theo một chiều: đổi ràng buộc, thêm một điều kiện hoặc yêu cầu tự chọn kỹ thuật thay vì báo trước chủ đề.

Tránh tăng đồng thời quá nhiều yếu tố. Nếu vừa đổi chủ đề, vừa rút thời gian và cấm mọi tra cứu, rất khó xác định nguyên nhân khi kết quả giảm.

### Khi có kết quả chấm tốt nhưng chưa giải thích được

Bổ sung nhiệm vụ giải thích, viết lại sau khoảng nghỉ hoặc tìm một tình huống mà cách làm gần giống sẽ sai. Kết quả được chấp nhận hữu ích, nhưng chưa tự cho biết mức độ hiểu hay khả năng áp dụng lại.

### Khi thiếu thời gian thực hiện

Phân biệt mục tiêu quá khó với lịch không khả thi. Nếu chỉ thực hiện được một trong bốn buổi dự kiến, hãy điều chỉnh khối lượng và tần suất trước khi kết luận về năng lực thuật toán.

## 10. Những mục tiêu dễ gây lệch hướng

| Mục tiêu chưa rõ hoặc khó kiểm soát | Cách sửa |
|---|---|
| “Tôi phải giỏi lập trình thi đấu trong một tháng.” | Chọn một năng lực nền, phạm vi bài và bằng chứng kiểm tra cuối tháng |
| “Mỗi ngày phải giải một bài bất kể mức độ.” | Đặt lịch luyện khả thi; chấp nhận một buổi dùng để hiểu sâu và sửa một bài |
| “Tôi sẽ học hết các thuật toán nâng cao.” | Chọn chủ đề tiếp theo dựa trên kỹ năng nền và loại bài đang làm được |
| “Chỉ cần được chấp nhận là hoàn thành mục tiêu học.” | Bổ sung yêu cầu tự giải thích, kiểm thử và nêu độ phức tạp |
| “Tôi không được xem bất kỳ gợi ý nào.” | Tách buổi học có hỗ trợ khỏi lần kiểm tra độc lập; ghi rõ mức hỗ trợ |
| “Phải đạt thứ hạng cụ thể ở mọi cuộc thi.” | Dùng thêm chỉ dấu có thể chủ động cải thiện, như đọc ràng buộc và giảm lỗi lặp lại |

Không có một nhịp học bắt buộc cho mọi người. Mục tiêu cần đủ thách thức để học thêm, đồng thời phù hợp với nền tảng và thời gian thực tế của bạn.

## 11. Tự kiểm tra

1. Vì sao hai người có cùng số bài được chấp nhận vẫn có thể cần hai kế hoạch học khác nhau?
2. Viết lại mục tiêu “học thuật toán nhanh hơn” thành một mục tiêu có phạm vi, hành động và bằng chứng cụ thể.
3. Một người làm đúng bài sau khi xem mã hoàn chỉnh. Có nên ghi lần đó là giải độc lập không? Nên làm gì để kiểm tra lại mức độ hiểu?
4. Nếu liên tục sai chỉ số trong bài tổng tiền tố, bước tiếp theo hợp lý là tăng ngay sang một cấu trúc dữ liệu phức tạp hơn hay củng cố kỹ năng nào?
5. Tại sao “học bốn buổi” và “giải thích được công thức tổng đoạn” là hai loại chỉ dấu khác nhau?

### Gợi ý đối chiếu

1. Họ có thể dùng mức hỗ trợ khác nhau, giải các nhóm bài khác nhau hoặc có nút thắt khác nhau trong quy trình giải bài. Cần quan sát cách làm, không chỉ đếm kết quả.
2. Ví dụ: “Trong hai tuần, trước mỗi bài về duyệt dãy, tôi ghi số lần lặp theo kích thước đầu vào; ở cuối giai đoạn, tôi tự phân tích thời gian và bộ nhớ của hai lời giải chưa gặp, rồi đối chiếu với giải thích đúng.” Phạm vi và số lượng có thể điều chỉnh theo nền tảng thực tế.
3. Không nên ghi là H0 theo quy ước của bài. Có thể đóng tài liệu, tự viết lại sau một khoảng nghỉ hoặc giải một biến thể mới và ghi rõ mức hỗ trợ của lần kiểm tra đó.
4. Củng cố cách đánh số, ý nghĩa của mảng tổng tiền tố và công thức trên các ca `l = 1`, `l = r`, `r = n`. Chọn nhiệm vụ nhắm vào lỗi đang lặp lại.
5. Bốn buổi phản ánh lượng hoạt động; giải thích công thức phản ánh một kết quả năng lực. Cần cả lịch thực hiện và bằng chứng học được gì.

## 12. Đối chiếu bài đánh giá đầu vào

Phần này dùng sau khi bạn đã thử bài A và B.

**Bài A:** có thể đọc phần tử đầu tiên làm giá trị lớn nhất hiện tại, rồi so sánh các phần tử sau. Cách đó xử lý được cả dãy toàn số âm vì `n ≥ 1`. Duyệt dãy một lần dùng `O(n)` thời gian; nếu xử lý ngay từng giá trị khi đọc, chỉ cần `O(1)` bộ nhớ phụ. Khởi tạo đáp án bằng `0` sẽ sai với ví dụ đã cho.

**Bài B:** cách cộng trực tiếp từng truy vấn có thể cần `O(nq)` thời gian trong trường hợp xấu nhất. Tổng tiền tố định nghĩa `p[0] = 0`, `p[i] = p[i - 1] + a[i]` cho phép tính tổng từ `l` đến `r` bằng `p[r] - p[l - 1]`. Tiền xử lý dùng `O(n)`, mỗi truy vấn dùng `O(1)`, tổng thời gian `O(n + q)` và bộ nhớ lưu tổng tiền tố `O(n)`. Độ lớn tổng có thể tới `2 × 10¹⁴`, nên kiểu số nguyên có dấu 32 bit không đủ.

Không cần đã biết tổng tiền tố mới được bắt đầu học module. Nếu phần đối chiếu này còn mới, đó có thể là chủ đề học kế tiếp sau khi bạn đã vững việc duyệt mảng và chỉ số.

## 13. Bản mục tiêu của chính bạn

Hoàn thành các dòng sau từ bằng chứng của buổi đánh giá, không từ một kỳ vọng chung chung:

```text
Tôi đang tự làm được:
Tôi thường vướng ở:
Bằng chứng quan sát được:
Một năng lực ưu tiên trong giai đoạn tới:
Nhóm bài hoặc chủ đề phù hợp:
Mức hỗ trợ được dùng khi học:
Nhiệm vụ kiểm tra mức tự chủ:
Số buổi và thời lượng thực tế:
Ngày hoặc mốc xem lại:
Nếu quá khó, tôi sẽ chia nhỏ bằng cách:
Nếu đã làm chủ, tôi sẽ tăng thử thách bằng cách:
```

Bản mục tiêu này nên dẫn đến một nhiệm vụ cụ thể ngay trong buổi tiếp theo, chẳng hạn viết đúng thao tác tìm cực trị, phân tích chi phí một vòng lặp lồng nhau hoặc tạo ca kiểm thử cho lỗi chỉ số. Sau mỗi giai đoạn, cập nhật kế hoạch theo bằng chứng mới thay vì giữ nguyên một nhãn trình độ ban đầu.