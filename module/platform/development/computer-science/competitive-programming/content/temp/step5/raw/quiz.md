1. Đề cho n tối đa 200.000 và cần sắp xếp toàn bộ dãy trong giới hạn thời gian thông thường; độ phức tạp nào hợp lý nhất?
A. Thuật toán O(n²) thường phù hợp để duyệt từng cặp vị trí.
B. Thuật toán O(n log n) là lựa chọn cần ưu tiên.
C. Thuật toán O(n³) thường đáp ứng đủ giới hạn.
D. Thuật toán O(2^n) thường chạy tốt với n lớn.
Đáp án đúng: B

2. Với n không quá 20, bài toán yêu cầu duyệt tất cả tập con của n phần tử; có tối đa bao nhiêu tập con?
A. Có n² tập con tương ứng mọi cặp vị trí.
B. Có n! tập con tương ứng các hoán vị.
C. Có 2^n tập con ứng với mọi cách chọn phần tử.
D. Có n log n tập con theo cách phân chia đôi.
Đáp án đúng: C

3. Mảng n phần tử không thay đổi, có q truy vấn tính tổng đoạn liên tiếp; cách tiền xử lý nào tối ưu cho nhiều truy vấn?
A. Duyệt từng đoạn O(n), không cần tiền xử lý.
B. Sắp xếp mảng O(n log n) cho từng truy vấn đoạn tổng.
C. Dùng hai vòng lặp O(n²) cho mọi truy vấn.
D. Lập tổng tiền tố O(n), trả mỗi truy vấn O(1).
Đáp án đúng: D

4. Đoạn mã có vòng ngoài i từ 1 đến n và vòng trong chạy đúng i lần; tổng số bước lặp thuộc bậc nào?
A. O(n) vì chỉ có một biến đếm chạy đến n.
B. O(n log n) vì vòng trong tăng dần theo i.
C. O(n²) vì tổng số lần lặp là n(n+1)/2.
D. O(2^n) vì mỗi vòng ngoài sinh hai nhánh.
Đáp án đúng: C

5. Bộ dữ liệu đầu vào chứa nhiều test độc lập nhưng dùng chung mảng đếm; lỗi nào dễ xảy ra nếu không đặt lại trạng thái?
A. Số phần tử test sau tự tăng lên thành gấp đôi.
B. Tần suất test trước làm sai số đếm trong test sau.
C. Độ phức tạp của chương trình tự đổi thành O(1).
D. Thứ tự xuất test sau được hệ thống chấm tự đảo.
Đáp án đúng: B

6. Có 100.000 số nguyên dương, mỗi số không quá 10^9; kiểu dữ liệu nào phù hợp để lưu tổng lớn nhất của dãy?
A. Số nguyên có dấu 64 bit để chứa đến 10^14.
B. Số nguyên có dấu 32 bit vì mỗi số còn vừa.
C. Kiểu boolean vì phép cộng chỉ dùng giá trị 0/1.
D. Số nguyên không dấu 16 bit vì mảng đã có n.
Đáp án đúng: A

7. Một bảng lưu đúng 1.000.000 số nguyên 64 bit liên tục, chưa tính phần phụ; ước lượng dung lượng dữ liệu là bao nhiêu?
A. Khoảng 1 MB vì mỗi số chỉ chiếm 1 byte.
B. Khoảng 80 MB vì mỗi số chiếm 80 byte.
C. Khoảng 8 MB vì mỗi số chiếm 8 byte.
D. Khoảng 8 KB vì mọi số dùng chung một ô.
Đáp án đúng: C

8. Đồ thị đường thẳng gồm 300.000 đỉnh có thể khiến DFS đệ quy vượt giới hạn stack; hướng cài đặt nào phù hợp?
A. Giữ đệ quy và tăng số cạnh của từng đỉnh trong danh sách kề.
B. Đổi DFS thành duyệt mọi cặp đỉnh bằng hai vòng lặp.
C. Dùng mảng kề nhưng vẫn gọi đệ quy sâu 300.000 tầng.
D. Duyệt DFS bằng stack tường minh để tránh đệ quy sâu.
Đáp án đúng: D

9. Một mảng đã sắp xếp tăng dần cần trả lời nhiều câu hỏi một giá trị có tồn tại không; thao tác truy vấn nào phù hợp?
A. Quét tuần tự cả mảng với thời gian O(n) cho mỗi truy vấn.
B. Tìm nhị phân với O(log n) trên mảng đã sắp xếp.
C. Sắp xếp lại toàn mảng với thời gian O(n log n).
D. Duyệt mọi cặp phần tử với thời gian O(n²).
Đáp án đúng: B

10. Cần sắp xếp thí sinh theo điểm giảm dần và giữ nguyên thứ tự nhập nếu bằng điểm; giải pháp nào phù hợp?
A. Sắp xếp ổn định theo điểm giảm dần.
B. Sắp xếp không ổn định theo điểm giảm dần.
C. Đảo ngược toàn bộ mảng sau khi sắp xếp.
D. Chỉ sắp xếp theo chỉ số nhập tăng dần.
Đáp án đúng: A

11. Mảng số nguyên đã tăng dần, cần tìm hai phần tử có tổng bằng S; với hai con trỏ ở hai đầu, nếu tổng đang nhỏ hơn S thì làm gì?
A. Tăng con trỏ trái để xét tổng lớn hơn.
B. Giảm con trỏ phải để xét tổng nhỏ hơn.
C. Giữ nguyên hai con trỏ và tính lại tổng.
D. Đảo mảng rồi xét lại chính hai vị trí.
Đáp án đúng: A

12. Với mảng đánh chỉ số từ 0 và P[0]=0, P[i+1]=P[i]+a[i], công thức tổng đoạn [l,r] là gì?
A. P[r] - P[l], vì không cần phần tử cuối.
B. P[r+1] - P[l], với l và r đều được lấy.
C. P[r+1] + P[l], vì hai tiền tố phải cộng.
D. P[l+1] - P[r], vì đoạn đi từ trái sang phải.
Đáp án đúng: B

13. Cho phép cộng x vào mọi phần tử của đoạn [l,r] qua mảng hiệu; hai mốc cập nhật thích hợp là gì?
A. Cộng x tại l, cộng x tại r+1 rồi tính tiền tố mảng hiệu.
B. Trừ x tại l, cộng x tại r+1 trong mảng hiệu.
C. Cộng x tại l, trừ x tại r+1 nếu vị trí tồn tại.
D. Cộng x tại l, trừ x tại r trong mảng hiệu.
Đáp án đúng: C

14. Bài tìm đoạn ngắn nhất có tổng ít nhất S với mọi phần tử dương; vì sao cửa sổ trượt có thể dùng được?
A. Mọi đoạn cùng độ dài luôn có tổng bằng nhau.
B. Dịch biên làm tổng thay đổi theo chiều có thể kiểm soát.
C. Sắp xếp tăng dần không làm thay đổi tổng mọi đoạn.
D. Vị trí của phần tử lớn nhất luôn nằm ở đầu đoạn.
Đáp án đúng: B

15. Vì sao cách hai con trỏ dựa trên tính đơn điệu của tổng cửa sổ có thể sai nếu dãy chứa số âm?
A. Số âm khiến mọi phép cộng tự vượt phạm vi 64 bit.
B. Số âm làm thứ tự phần tử trong mảng bị đảo.
C. Số âm buộc độ dài mọi cửa sổ phải bằng nhau.
D. Khi dịch một biên, tổng không còn biến đổi đơn điệu.
Đáp án đúng: D

16. Bài đếm tần suất 100.000 khóa nguyên phân tán rất rộng; cấu trúc nào thường cho thời gian trung bình gần O(n)?
A. Mảng đặc dài đến giá trị khóa lớn nhất để lưu mọi số đếm.
B. Bảng băm đếm số lần xuất hiện của từng khóa.
C. Tìm tuyến tính trong danh sách sau mỗi lần thêm.
D. Sắp xếp lại toàn bộ dãy sau mỗi phần tử.
Đáp án đúng: B

17. Một bài tối ưu giá trị nhỏ nhất x sao cho điều kiện khả thi là đơn điệu theo x; kỹ thuật nào đáng thử?
A. Tìm nhị phân đáp án với hàm kiểm tra tính khả thi.
B. Duyệt mọi hoán vị theo thứ tự từ điển.
C. Dùng DFS để xét mọi trạng thái chưa cắt tỉa.
D. Chọn một giá trị ngẫu nhiên rồi dừng ngay.
Đáp án đúng: A

18. Cần chọn nhiều khoảng thời gian không chồng nhau nhất, mỗi khoảng có giờ bắt đầu và kết thúc; quy tắc tham lam nào chuẩn?
A. Lần lượt chọn khoảng bắt đầu muộn nhất bất kể xung đột.
B. Lần lượt chọn khoảng dài nhất trong các khoảng còn lại.
C. Lần lượt chọn khoảng có giờ bắt đầu sớm nhất bất kể kết thúc.
D. Lần lượt chọn khoảng kết thúc sớm nhất còn hợp lệ.
Đáp án đúng: D

19. Với mệnh giá đồng xu 1, 3 và 4, cần đổi số tiền 6 ít đồng nhất; phản ví dụ nào bác bỏ chọn xu lớn nhất trước?
A. Chọn 4+1+1 dùng ba xu, bằng đúng 3+3 ba xu.
B. Chọn 3+3 dùng hai xu, trong khi 4+1+1 cũng hai xu.
C. Chọn 4+1+1 dùng hai xu, trong khi 3+3 ba xu.
D. Chọn 4+1+1 dùng ba xu, trong khi 3+3 chỉ hai xu.
Đáp án đúng: D

20. Khi đề xuất thuật toán tham lam cho một bài tối ưu, loại lập luận nào có thể chứng minh tính đúng?
A. Chứng minh bằng phép trao đổi trên lời giải tối ưu.
B. Một vài test mẫu cho kết quả đúng với lựa chọn tham lam.
C. Thời gian chạy nhanh hơn thuật toán duyệt tất cả trường hợp.
D. Kết quả trên dữ liệu ngẫu nhiên thường bằng một lời giải mẫu.
Đáp án đúng: A

21. Với bài ba lô 0/1 cập nhật DP một chiều cho từng vật, nên duyệt sức chứa theo hướng nào để không dùng vật hai lần?
A. Duyệt tăng dần từ trọng lượng vật đến giới hạn.
B. Duyệt ngẫu nhiên mọi sức chứa mỗi khi thêm vật.
C. Duyệt sức chứa giảm dần để không dùng lại vật.
D. Chỉ duyệt sức chứa bằng đúng trọng lượng của vật.
Đáp án đúng: C

22. Với ba lô không giới hạn số lần chọn mỗi loại vật, hướng cập nhật DP một chiều nào cho phép dùng lại loại đang xét?
A. Duyệt giảm dần để ngăn dùng lại vật đang xét trong cùng vòng.
B. Chỉ duyệt đúng một sức chứa cho mỗi loại vật.
C. Đóng băng trạng thái mới tới khi xét vật kế tiếp.
D. Duyệt sức chứa tăng dần để tái sử dụng trạng thái mới.
Đáp án đúng: D

23. Bài tìm độ dài dãy con chung dài nhất của hai chuỗi độ dài n và m thường có DP theo cặp vị trí; thời gian tiêu chuẩn là bao nhiêu?
A. O(n+m) vì chỉ duyệt từng chuỗi đúng một lần.
B. O(log(n+m)) vì có thể tìm nhị phân mọi cặp.
C. O(nm) vì xét các cặp vị trí hai chuỗi.
D. O(2^(n+m)) vì luôn phải duyệt mọi tập con.
Đáp án đúng: C

24. Trong đồ thị có hướng không chu trình, cần tính số đường đi từ một đỉnh nguồn đến mỗi đỉnh; thứ tự xử lý nào phù hợp?
A. Theo thứ tự tô pô để truyền số đường đi dọc các cạnh.
B. Theo thứ tự số hiệu đỉnh, bất kể chiều các cạnh.
C. Theo thứ tự ngẫu nhiên rồi chỉ cập nhật mỗi đỉnh một lần.
D. Theo thứ tự giảm dần bậc vào mà không xét đường đi.
Đáp án đúng: A

25. Đồ thị không trọng số cần tìm số cạnh ít nhất từ đỉnh s đến các đỉnh khác; thuật toán nào đáp ứng trực tiếp?
A. BFS theo từng lớp khoảng cách tính bằng số cạnh.
B. DFS theo một nhánh sâu nhất rồi lấy độ sâu đầu tiên.
C. Dijkstra với cạnh có trọng số âm giả định.
D. Sắp xếp các đỉnh theo thứ tự nhãn tăng dần.
Đáp án đúng: A

26. Thuật toán Dijkstra với cách chốt khoảng cách thông thường đòi hỏi điều kiện nào trên trọng số cạnh?
A. Mọi cạnh phải có trọng số khác nhau từng đôi.
B. Mọi trọng số cạnh đều không âm trong đồ thị.
C. Đồ thị bắt buộc phải là đồ thị không hướng.
D. Các đỉnh cần được đánh nhãn liên tục từ số 1.
Đáp án đúng: B

27. Với đồ thị có cạnh âm và cần phát hiện chu trình âm đi tới được từ nguồn, thuật toán nào thường phù hợp?
A. BFS không trọng số vì mỗi cạnh đều được xem là một bước.
B. Chạy Bellman-Ford rồi kiểm tra lượt thư giãn tiếp theo.
C. Dijkstra giữ nguyên quy tắc chốt đỉnh đầu tiên.
D. DFS một lần và lấy độ sâu làm khoảng cách.
Đáp án đúng: B

28. Nếu thuật toán sắp xếp tô pô không thể đưa đủ n đỉnh của đồ thị có hướng vào kết quả, kết luận nào phù hợp?
A. Đồ thị không liên thông nhưng vẫn chắc chắn không có chu trình.
B. Đồ thị có một đỉnh bậc ra bằng 0 nên không thể sắp xếp.
C. Đồ thị có nhiều đường đi nhưng luôn có thứ tự tô pô.
D. Đồ thị có chu trình nên không tồn tại thứ tự tô pô đầy đủ.
Đáp án đúng: D

29. Bài cho thêm dần cạnh vô hướng và hỏi hai đỉnh có cùng thành phần liên thông không; cấu trúc nào phù hợp?
A. Hàng đợi ưu tiên chỉ lưu cạnh có trọng số nhỏ nhất hiện tại.
B. Mảng cộng dồn chỉ lưu tổng số cạnh của đồ thị.
C. Dùng DSU với thao tác hợp nhất và tìm đại diện.
D. Stack chỉ lưu đường đi DFS của lần truy vấn đầu.
Đáp án đúng: C

30. Mảng cần hỗ trợ cập nhật một vị trí và tính tổng một đoạn bất kỳ nhiều lần; cấu trúc nào có cả hai thao tác O(log n)?
A. Mảng thường và quét hết đoạn sau mỗi cập nhật.
B. Segment tree lưu tổng các đoạn của mảng.
C. Bảng tiền tố cố định không xây lại khi giá trị thay đổi.
D. Danh sách liên kết tìm từng phần tử của đoạn.
Đáp án đúng: B

31. Fenwick tree lưu tổng tiền tố với cập nhật cộng tại một vị trí; độ phức tạp mỗi thao tác là gì?
A. O(1) cho mọi truy vấn, không cần tiền xử lý.
B. O(n) cho cập nhật điểm và O(n²) cho tổng.
C. O(log n) cho cập nhật điểm và tổng tiền tố.
D. O(n log n) cho từng bước cập nhật và đọc.
Đáp án đúng: C

32. Trong mảng đã sắp xếp, cần tìm chỉ số đầu tiên có a[i] >= x; phép tìm nhị phân nào đúng?
A. Lower bound: phần tử đầu tiên không nhỏ hơn x.
B. Upper bound: phần tử đầu tiên lớn hơn hẳn x.
C. Tìm phần tử cuối cùng có giá trị nhỏ hơn x.
D. Tìm phần tử gần x nhất theo chênh lệch tuyệt đối.
Đáp án đúng: A

33. Khi tính vị trí giữa trong tìm kiếm nhị phân với chỉ số nguyên không âm, biểu thức nào giảm nguy cơ tràn của l+r?
A. mid = l + (r - l) / 2 với phép chia nguyên.
B. mid = (l + r) / 2 mà không kiểm tra tràn.
C. mid = l + r vì bỏ phép chia sẽ tránh tràn.
D. mid = l * r / 2 để giữ biên độ của chỉ số.
Đáp án đúng: A

34. Với số âm x và mô-đun dương p, công thức nào đưa phần dư về khoảng từ 0 đến p-1?
A. Dùng x % p và luôn mặc định kết quả không âm.
B. Dùng x / p vì phép chia luôn là phép lấy dư.
C. Dùng ((x % p) + p) % p khi ngôn ngữ cho dư âm.
D. Dùng (x + 1) % p dù x có thể rất âm.
Đáp án đúng: C

35. Cần tính a^b modulo p khi b có thể lên tới 10^18; phương pháp nào hiệu quả?
A. Nhân a với chính nó đúng b lần rồi mới tính phần dư.
B. Tạo toàn bộ bảng giá trị a^1 đến a^b trước.
C. Lũy thừa nhị phân với O(log b) phép nhân.
D. Duyệt mọi ước của b rồi cộng các kết quả lại.
Đáp án đúng: C

36. Duyệt bốn ô lân cận trên lưới n hàng, m cột đánh chỉ số từ 0; điều kiện nào cần kiểm tra trước khi đọc ô mới?
A. 0 <= hàng <= n và 0 <= cột <= m cho từng ô.
B. 0 < hàng < n và 0 < cột < m cho mọi ô.
C. 0 <= hàng < m và 0 <= cột < n cho mọi ô.
D. 0 <= hàng < n và 0 <= cột < m cho từng ô.
Đáp án đúng: D

37. Bài yêu cầu kết quả số thực có sai số tuyệt đối không quá 10^-6; cách so sánh nào phù hợp trong kiểm thử?
A. Kiểm tra |kết quả - đáp án| <= 10^-6.
B. Đòi kết quả phải có cùng chuỗi ký tự in ra.
C. Đòi phần nguyên bằng nhau rồi bỏ qua phần lẻ.
D. Chỉ kiểm tra kết quả có ít nhất sáu chữ số.
Đáp án đúng: A

38. Lời giải đúng trên ví dụ nhưng bị Wrong Answer ở test ẩn; bước khắc phục nào phù hợp nhất?
A. Tạo ca biên và so lại yêu cầu đề để tìm sai lệch.
B. Tăng giới hạn thời gian trong chương trình đã nộp.
C. Chuyển sang xuất thêm thông báo gỡ lỗi ở stdout.
D. Bỏ qua test ẩn vì ví dụ chính thức đã đúng.
Đáp án đúng: A

39. Lời giải bị Time Limit Exceeded khi n đạt cực đại; ưu tiên phân tích nào có ích nhất?
A. Chỉ thay đổi tên biến để trình biên dịch dễ tối ưu.
B. Tăng dung lượng bộ nhớ cấp phát cho mọi mảng.
C. Đổi định dạng thông báo kết quả mà giữ thuật toán.
D. Ước lượng số phép toán theo ràng buộc lớn nhất.
Đáp án đúng: D

40. Một bảng DP kích thước n*m vượt giới hạn bộ nhớ, nhưng mỗi hàng chỉ phụ thuộc hàng trước; cách tiết kiệm nào phù hợp?
A. Nhân đôi số hàng để giảm số phép tính từng bước.
B. Giữ hai hàng DP và luân phiên cập nhật trạng thái.
C. Giữ thêm toàn bộ các bảng DP cho từng test case.
D. Sắp xếp các hàng sau mỗi lần cập nhật bảng.
Đáp án đúng: B

41. Bài chạy bị Runtime Error ngay trên trường hợp nhỏ có chỉ số bằng n; nguyên nhân nào nên được kiểm tra?
A. Độ phức tạp O(n log n) khi dữ liệu tăng dần.
B. Thiếu khoảng trắng cuối dòng trong phần kết quả.
C. Truy cập phần tử ngoài giới hạn mảng hợp lệ.
D. Thuật toán tìm kiếm trả về thứ tự không ổn định.
Đáp án đúng: C

42. Muốn kiểm chứng thuật toán tối ưu bằng cách so sánh với lời giải chậm đáng tin, nên tự tạo dữ liệu thế nào?
A. Sinh test lớn nhất rồi bỏ qua lời giải chậm không chạy được.
B. Sinh test nhỏ ngẫu nhiên rồi đối chiếu hai kết quả.
C. Chỉ sử dụng lại nguyên các ví dụ được in trong đề.
D. Sinh một test rất dễ và kết luận thuật toán luôn đúng.
Đáp án đúng: B

43. Để phát hiện lỗi chỉ xuất hiện ở dữ liệu xấu, bộ test tự tạo nên gồm nhóm nào?
A. Chỉ các dãy tăng dần có phần tử đều khác nhau.
B. Chỉ những bộ dữ liệu nhỏ có đúng hai phần tử.
C. Chỉ các bộ dữ liệu ngẫu nhiên không kiểm tra biên.
D. N nhỏ/lớn, giá trị biên, trùng lặp và thứ tự đặc biệt.
Đáp án đúng: D

44. Hệ thống chấm trả Compilation Error trước khi chạy test; bước xử lý nào cần thực hiện trước?
A. Ước lượng lại độ phức tạp ở test lớn nhất trước khi đọc lỗi.
B. Sinh thêm test ngẫu nhiên để tìm phản ví dụ.
C. So kết quả stdout với tệp đáp án của test mẫu.
D. Kiểm tra thông báo lỗi biên dịch và bản ngôn ngữ.
Đáp án đúng: D