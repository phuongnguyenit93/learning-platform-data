# Bộ giải lựa chọn chiến lược tìm kiếm và phạm vi quyền quyết định

Trong lập trình khai báo, người viết mô tả bài toán bằng biến, miền giá trị, quan hệ, ràng buộc và có thể cả mục tiêu tối ưu. Bộ giải (solver) nhận mô hình đó rồi tìm lời giải. Một câu hỏi quan trọng là: ai quyết định cách tìm? Người viết mô hình phải chỉ định từng bước, hay solver được tự chọn thứ tự thử biến, giá trị và chiến lược quay lui?

Thông thường, mô hình quy định lời giải nào được chấp nhận; solver được quyền chọn cách khám phá không gian lời giải để tìm ra một lời giải phù hợp. Quyền tự chủ này giúp engine áp dụng heuristic, lan truyền ràng buộc, tìm kiếm song song và tối ưu theo dữ liệu thực tế. Nhưng quyền đó có giới hạn: solver phải tôn trọng ngữ nghĩa mô hình và các bảo đảm mà ứng dụng yêu cầu. Khi có giới hạn thời gian, chỉ trả nghiệm đầu tiên hoặc dùng thuật toán không đầy đủ, cách tìm kiếm còn có thể ảnh hưởng đến mức bảo đảm mà người gọi nhận được.

## 1. Tách đặc tả bài toán khỏi cách tìm lời giải

Hãy xét bài toán lập lịch cho một nhóm công việc. Mỗi công việc cần một khoảng thời gian, được gán cho một máy, không được chồng lấn với công việc khác trên cùng máy và có thể có quan hệ trước-sau. Mục tiêu là hoàn thành toàn bộ công việc sớm nhất.

Ta có thể mô tả bài toán ở mức khái niệm:

```text
Biến quyết định:
  start[j]   = thời điểm bắt đầu công việc j
  machine[j] = máy được gán cho công việc j

Miền giá trị:
  0 <= start[j] <= horizon
  machine[j] thuộc tập máy khả dụng

Ràng buộc:
  - Mỗi công việc được gán đúng một máy.
  - Hai công việc trên cùng máy không được chồng lấn.
  - Nếu A phải xong trước B thì start[B] >= start[A] + duration[A].

Mục tiêu:
  Tối thiểu hóa thời điểm kết thúc muộn nhất của các công việc.
```

Đây là đặc tả khai báo: nó xác định những lịch nào hợp lệ và lịch tốt hơn được đánh giá ra sao. Nó chưa chỉ định phải gán công việc A trước B, phải thử máy số 1 trước hay phải dùng quay lui theo một thứ tự cố định.

Một cách viết mệnh lệnh có thể mô tả cụ thể cách tạo lịch: chọn công việc, chọn máy, tìm khoảng trống, kiểm tra xung đột, rồi quay lại nếu không còn chỗ. Cách viết khai báo giao phần lớn quyết định khám phá đó cho solver. Cả hai cách có thể giải cùng bài toán, nhưng ranh giới trách nhiệm khác nhau.

## 2. Không gian tìm kiếm hình thành như thế nào?

Mỗi biến quyết định có một miền giá trị. Ví dụ, `machine[A]` có thể nhận một trong ba máy; `start[A]` có thể nhận một số thời điểm trong khoảng cho phép. Nếu có nhiều biến, số tổ hợp có thể tăng rất nhanh. Solver cần loại bỏ các lựa chọn không thể dẫn đến lời giải và tổ chức việc thử các lựa chọn còn lại.

Với bài toán ràng buộc (Constraint Satisfaction Problem, CSP), một trạng thái tìm kiếm thường chứa các miền giá trị hiện còn có thể dùng cho từng biến. Khi solver quyết định một biến nhận một giá trị, nó thu hẹp miền tương ứng rồi lan truyền hệ quả sang các biến liên quan. Nếu một miền trở thành rỗng, nhánh đó mâu thuẫn và solver phải quay lui hoặc loại bỏ nhánh.

Có thể hình dung chu trình tổng quát như sau:

```text
Mô hình biến, miền và ràng buộc
              |
              v
      Lan truyền ràng buộc
              |
              v
     Có mâu thuẫn hay không?
        /             \
      Có               Không
      |                  |
      v                  v
  Quay lui       Đã gán hết biến?
                    /       \
                  Rồi       Chưa
                   |          |
                   v          v
             Ghi nhận nghiệm  Chọn biến và giá trị
                              |
                              v
                         Tạo nhánh mới
```

Sơ đồ là mô hình khái quát. Solver thực tế có thể dùng cấu trúc dữ liệu, bộ lan truyền, chiến lược học từ mâu thuẫn hoặc cơ chế song song phức tạp hơn.

## 3. Solver có thể tự quyết định những gì?

Phạm vi quyền quyết định thường gồm một số nhóm sau.

### Chọn biến tiếp theo

Khi còn nhiều biến chưa được gán, solver quyết định biến nào nên xử lý trước. Một số heuristic phổ biến:

- **First fail / minimum remaining values (MRV):** chọn biến có miền giá trị còn ít lựa chọn nhất. Biến khó thường được xử lý sớm để phát hiện mâu thuẫn nhanh.
- **Degree heuristic:** ưu tiên biến đang tham gia nhiều ràng buộc với các biến chưa gán khác, vì quyết định đó có thể ảnh hưởng đến nhiều phần còn lại.
- **Kết hợp heuristic:** đánh giá đồng thời kích thước miền và mức độ liên kết để chọn biến.

Ví dụ, nếu công việc A chỉ có một máy khả dụng còn công việc B có ba máy, solver có thể gán A trước. Nếu chọn B trước và gán máy không phù hợp, solver có thể tự tạo thêm công việc quay lui.

### Chọn giá trị tiếp theo

Sau khi chọn biến, solver quyết định thử giá trị nào trước:

- **Least constraining value:** thử giá trị dự kiến loại bỏ ít lựa chọn của các biến khác nhất.
- **Giá trị theo thứ tự miền:** thử từ nhỏ đến lớn, hoặc theo một thứ tự do mô hình/cấu hình cung cấp.
- **Giá trị theo chi phí ước lượng:** ưu tiên lựa chọn có vẻ tạo ra nghiệm tốt hơn cho mục tiêu tối ưu.

Giá trị được thử đầu tiên không mặc nhiên là giá trị đúng hoặc tối ưu. Nó chỉ là lựa chọn tiếp theo trong quá trình tìm kiếm.

### Chọn cách phân nhánh

Solver có thể chia bài toán theo nhiều dạng. Với biến rời rạc, một nhánh có thể thử `machine[A] = M1`, nhánh khác thử `machine[A] != M1`. Với biến số nguyên, solver có thể chia miền thành hai khoảng, ví dụ `start[A] <= 5` và `start[A] >= 6`. Cách chia nhánh ảnh hưởng kích thước cây tìm kiếm và tốc độ phát hiện mâu thuẫn.

### Chọn mức độ lan truyền

Lan truyền ràng buộc (constraint propagation) suy ra các giá trị không thể dùng từ những ràng buộc hiện tại. Chẳng hạn, nếu A chiếm máy M1 trong khoảng thời gian 2 đến 5, các công việc khác không thể được xếp chồng lên khoảng đó trên cùng máy.

Các thuật toán lan truyền khác nhau có mức mạnh và chi phí khác nhau. Một bộ lan truyền mạnh có thể loại được nhiều giá trị hơn nhưng tốn thời gian mỗi lần cập nhật. Một bộ lan truyền nhẹ hơn chạy nhanh hơn trên mỗi bước nhưng có thể để lại nhiều nhánh phải tìm kiếm. Miễn là phép suy luận chỉ loại bỏ lựa chọn thật sự không thể xuất hiện trong lời giải hợp lệ, việc dùng mức lan truyền khác nhau không làm thay đổi tập nghiệm.

### Quay lui, học từ mâu thuẫn và khởi động lại

Khi một nhánh dẫn đến mâu thuẫn, solver có thể quay lui về quyết định trước đó và thử lựa chọn khác. Một số solver còn phân tích nguyên nhân mâu thuẫn, học thêm ràng buộc loại bỏ tổ hợp tương tự trong tương lai (conflict learning hoặc nogood learning). Solver cũng có thể khởi động lại quá trình tìm kiếm sau một số lượng xung đột nhất định nhưng vẫn giữ lại thông tin đã học.

Những kỹ thuật này thay đổi cách khám phá không gian tìm kiếm. Với một bộ giải đầy đủ và chạy đến khi kết thúc, chúng không được phép làm mất một nghiệm hợp lệ hoặc tuyên bố sai rằng bài toán vô nghiệm.

## 4. Heuristic điều khiển thứ tự tìm kiếm, không thay thế mục tiêu nghiệp vụ

Heuristic là quy tắc kinh nghiệm giúp solver quyết định nên thử gì trước. Chẳng hạn, chọn biến có miền nhỏ nhất thường giúp phát hiện mâu thuẫn sớm; chọn giá trị ít hạn chế các biến khác có thể giữ lại nhiều khả năng cho phần còn lại.

Heuristic không đồng nghĩa với hàm mục tiêu. Với bài toán lập lịch, mục tiêu có thể là tối thiểu hóa thời điểm hoàn tất cuối cùng. Heuristic có thể ưu tiên công việc có thời lượng dài trước để nhanh chóng tạo một lịch tốt, nhưng điều đó không chứng minh lịch đầu tiên tìm được có makespan nhỏ nhất.

Hãy phân biệt ba khái niệm:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Ràng buộc cứng | Xác định điều bắt buộc đúng | Hai công việc cùng máy không được chồng lấn |
| Hàm mục tiêu | Xếp hạng các nghiệm hợp lệ | Tối thiểu hóa thời điểm hoàn tất cuối cùng |
| Heuristic tìm kiếm | Chọn thứ tự khám phá | Thử công việc ít lựa chọn trước |

Nếu một yêu cầu nghiệp vụ quan trọng, hãy thể hiện nó bằng ràng buộc hoặc mục tiêu. Đừng chỉ mã hóa nó thành heuristic rồi kỳ vọng solver luôn chọn đúng, vì heuristic có thể thay đổi giữa phiên bản, cấu hình hoặc lần chạy.

## 5. Tìm một nghiệm khác với chứng minh tối ưu

Với bài toán chỉ cần thỏa mãn ràng buộc, solver có thể dừng khi tìm thấy một nghiệm hợp lệ nếu hợp đồng cho phép “bất kỳ nghiệm nào”. Nhưng với bài toán tối ưu, tìm được một nghiệm tốt chưa đủ để kết luận đó là nghiệm tốt nhất.

Một chiến lược phổ biến là branch and bound:

1. Tìm một nghiệm khả thi và ghi nhận giá trị mục tiêu tốt nhất hiện tại (incumbent).
2. Chia không gian còn lại thành các nhánh.
3. Tính cận dưới hoặc cận trên cho mỗi nhánh tùy bài toán tối thiểu hóa hay tối đa hóa.
4. Nếu cận chứng minh nhánh đó không thể tốt hơn nghiệm incumbent, loại bỏ nhánh.
5. Tiếp tục cho đến khi không còn nhánh nào có thể cải thiện nghiệm, khi đó solver có thể chứng minh tối ưu.

Ví dụ, một solver tìm được lịch hoàn tất trong 12 giờ. Đây là nghiệm khả thi có makespan bằng 12. Nếu solver chưa chứng minh không tồn tại lịch nào hoàn tất trong 11 giờ hoặc ít hơn, ứng dụng chỉ nên nói đã tìm được lịch 12 giờ, không nên tuyên bố đây là lịch tối ưu.

Với thuật toán tìm kiếm cục bộ hoặc heuristic không đầy đủ, solver có thể tìm được nghiệm tốt nhưng không có bảo đảm tìm thấy nghiệm nếu tồn tại, cũng không nhất thiết chứng minh tối ưu. Điều này có thể phù hợp với bài toán lớn cần kết quả nhanh, miễn là ứng dụng hiểu và công bố đúng mức bảo đảm.

## 6. Phạm vi quyền quyết định của solver

Có thể chia trách nhiệm thành ba lớp:

| Chủ thể | Quyết định chính | Những gì phải được bảo toàn |
|---|---|---|
| Người mô hình hóa | Biến, miền, ràng buộc cứng, mục tiêu, điều kiện chấp nhận | Đúng nghiệp vụ và đầy đủ các quy tắc cần thiết |
| Solver / engine | Chọn biến, giá trị, nhánh, bộ lan truyền, heuristic, restart, song song hóa | Ngữ nghĩa mô hình và các bảo đảm thuật toán đã cam kết |
| Ứng dụng gọi solver | Chọn ngân sách thời gian, bộ nhớ, số luồng, seed, số nghiệm cần lấy, chế độ tối ưu | Xử lý đúng trạng thái trả về và giới hạn vận hành |

Người mô hình hóa có thể cung cấp gợi ý tìm kiếm (search hint), ví dụ ưu tiên biến có miền nhỏ hoặc một thứ tự giá trị. Gợi ý thường nhằm cải thiện hiệu năng; nó không nên âm thầm biến thành một quy tắc nghiệp vụ. Nếu ứng dụng cần một lựa chọn cụ thể, hãy thêm ràng buộc hoặc mục tiêu phá hòa rõ ràng.

Quyền tự chủ của solver cũng phụ thuộc API. Một thư viện có thể cho phép chọn chiến lược phân nhánh hoặc bộ lan truyền; một hệ thống khác chỉ cho phép cung cấp mô hình và một số tùy chọn cấp cao. Không nên giả định mọi engine đều cho người dùng kiểm soát cùng một mức.

## 7. Khi nào chiến lược tìm kiếm làm thay đổi điều người gọi nhận được?

Nếu solver chạy đầy đủ, sound và complete, việc đổi thứ tự thử biến hoặc giá trị chỉ làm thay đổi thời gian và thứ tự tìm thấy nghiệm; tập nghiệm cuối cùng vẫn giữ nguyên. Nhưng ứng dụng thường không chạy vô hạn. Ngân sách thời gian, số nút tìm kiếm, giới hạn bộ nhớ hoặc yêu cầu dừng ngay khi có nghiệm đầu tiên khiến chiến lược có thể ảnh hưởng đến kết quả quan sát được.

Hãy phân biệt các trạng thái trả về thường gặp. Tên gọi cụ thể tùy thư viện, nhưng ý nghĩa có thể là:

- **Có nghiệm khả thi:** đã tìm thấy ít nhất một nghiệm thỏa mọi ràng buộc.
- **Đã chứng minh tối ưu:** đã tìm được nghiệm và chứng minh không có nghiệm tốt hơn.
- **Vô nghiệm:** đã chứng minh không có nghiệm thỏa mô hình.
- **Chưa kết luận:** hết thời gian hoặc tài nguyên trước khi chứng minh có nghiệm tối ưu hay vô nghiệm; có thể đã có hoặc chưa có nghiệm khả thi.

Không được diễn giải “chưa kết luận” thành “vô nghiệm”. Cũng không được diễn giải một nghiệm khả thi thành “tối ưu” khi solver chưa có chứng minh.

Ví dụ, hai chiến lược có thể dẫn đến kết quả khác nhau trong cùng giới hạn 10 giây:

| Chiến lược | Điều có thể xảy ra trước khi hết thời gian |
|---|---|
| Ưu tiên nhánh tạo nghiệm nhanh | Tìm được một lịch hợp lệ, nhưng còn khoảng cách tối ưu chưa được chứng minh |
| Ưu tiên cận và nhánh hứa hẹn | Chưa tìm được nghiệm khả thi, nhưng đã loại bỏ nhiều vùng tìm kiếm |

Đây không nhất thiết là lỗi solver. Ứng dụng đã yêu cầu dừng ở một ngân sách hữu hạn, vì vậy cần thiết kế cách xử lý kết quả phù hợp với mức bảo đảm mong muốn.

## 8. Tính tái lập và tính không xác định

Hai lần chạy cùng một mô hình có thể tìm thấy các nghiệm khác nhau nếu có nhiều nghiệm hợp lệ. Điều này có thể xuất phát từ heuristic, random seed, thứ tự duyệt miền, số luồng hoặc khác biệt giữa phiên bản solver.

Nếu hợp đồng chấp nhận bất kỳ nghiệm hợp lệ nào, khác biệt đó không làm sai kết quả. Nếu ứng dụng cần kết quả tái lập để so sánh, kiểm toán hoặc tạo bản dựng, cần xác định rõ yêu cầu:

- Nếu chỉ cần kết quả tối ưu, kiểm tra trạng thái chứng minh tối ưu và giá trị mục tiêu.
- Nếu cần một nghiệm tối ưu duy nhất, bổ sung tiêu chí phá hòa ổn định, chẳng hạn tối thiểu hóa tiếp vector quyết định theo thứ tự khóa xác định.
- Nếu cần lặp lại cùng quá trình tìm kiếm, có thể cố định seed, phiên bản solver, cấu hình và mức song song. Đây là biện pháp tái lập vận hành, không thay thế một hợp đồng kết quả rõ ràng.

Seed cố định không bảo đảm mọi phiên bản hay mọi môi trường sẽ tạo cùng kết quả. Thay đổi thuật toán, cấu trúc dữ liệu hoặc lịch chạy luồng vẫn có thể làm thứ tự khám phá khác đi. Nếu tính ổn định của kết quả là yêu cầu nghiệp vụ, hãy mô hình hóa quy tắc chọn kết quả thay vì chỉ khóa seed.

## 9. Logic programming và các engine khai báo khác

Ý tưởng tách mô tả khỏi chiến lược thực thi xuất hiện ở nhiều dạng lập trình khai báo, nhưng quyền quyết định cụ thể phụ thuộc ngữ nghĩa của từng hệ thống.

Trong lập trình logic, chương trình mô tả các quan hệ và truy vấn yêu cầu tìm các giá trị thỏa quan hệ đó. Một hệ Prolog phổ biến có thể dùng tìm kiếm depth-first và đánh giá mục tiêu từ trái sang phải; thứ tự mệnh đề và mục tiêu khi ấy có thể ảnh hưởng đến thứ tự câu trả lời, khả năng kết thúc và hiệu năng. Đây là đặc điểm vận hành của hệ thực thi cụ thể. Người viết cần hiểu nó khi chương trình phụ thuộc vào hành vi đó.

Trong Datalog, engine thường tính quan hệ suy diễn đến điểm cố định. Các chiến lược như đánh giá bán ngây thơ (semi-naive evaluation), lập chỉ mục và thứ tự join có thể thay đổi chi phí tính toán. Với ngữ nghĩa tập hợp phù hợp, các chiến lược tương đương phải cho cùng quan hệ kết quả cuối cùng.

Trong SQL, query planner chọn thứ tự join, cách truy cập bảng và thuật toán kết hợp. Trong constraint programming, solver chọn biến, giá trị và cách lan truyền. Với desired state, controller chọn cách đối soát trạng thái thực tế với trạng thái đích. Mỗi engine có quyền tự chủ khác nhau; điều chung là chiến lược nội bộ chỉ được tự do trong phạm vi hợp đồng mà hệ thống định nghĩa.

## 10. Kiểm thử mô hình và kiểm thử chiến lược

Nên tách kiểm thử tính đúng của mô hình khỏi kiểm thử hiệu năng của chiến lược tìm kiếm.

**Kiểm thử mô hình:**

- Tạo các trường hợp nhỏ có thể liệt kê toàn bộ lời giải để so sánh kết quả solver.
- Kiểm tra mọi nghiệm trả về đều thỏa ràng buộc cứng.
- Tạo trường hợp vô nghiệm để xác nhận solver phân biệt được vô nghiệm với hết thời gian.
- Kiểm tra mục tiêu bằng cách tính lại giá trị từ nghiệm độc lập với solver.
- Với bài toán tối ưu, kiểm tra trạng thái chứng minh tối ưu và cận còn lại nếu API cung cấp.

**Kiểm thử chiến lược:**

- So sánh số nút tìm kiếm, thời gian, bộ nhớ và số lần quay lui giữa các heuristic.
- Dùng nhiều bộ dữ liệu đại diện, gồm cả trường hợp dễ và trường hợp có miền giá trị lớn.
- Chạy lại khi thay đổi seed hoặc số luồng nếu hệ thống cho phép, để hiểu mức biến động.
- Ghi lại phiên bản solver, cấu hình, seed, ngân sách và trạng thái kết thúc để có thể giải thích kết quả.

Không nên viết kiểm thử yêu cầu solver luôn trả về đúng một nghiệm cụ thể nếu mô hình cho phép nhiều nghiệm tương đương. Nếu muốn một nghiệm cụ thể, hãy thêm quy tắc phá hòa vào mô hình rồi kiểm thử hợp đồng đó.

## 11. Chọn mức tự chủ phù hợp

Hãy để solver tự chọn chiến lược khi mục tiêu chính là tìm một nghiệm hợp lệ hoặc tối ưu theo mô hình, còn thứ tự khám phá không có ý nghĩa nghiệp vụ. Điều này cho engine cơ hội tận dụng heuristic, propagation, học từ mâu thuẫn và song song hóa.

Hãy cung cấp search hint hoặc cấu hình khi đã có bằng chứng đo đạc cho thấy một chiến lược phù hợp với họ dữ liệu cụ thể. Xem chúng như quyết định vận hành cần được theo dõi, vì thay đổi dữ liệu hoặc phiên bản engine có thể làm heuristic cũ kém hiệu quả.

Hãy đưa quy tắc vào mô hình khi nó quyết định lời giải nào được chấp nhận hoặc lời giải nào được ưu tiên. Ràng buộc cứng định nghĩa tính hợp lệ; hàm mục tiêu định nghĩa chất lượng; tiêu chí phá hòa định nghĩa lựa chọn ổn định giữa các nghiệm ngang nhau. Đừng giao những yêu cầu đó cho thứ tự tìm kiếm tình cờ.

Khi thiết kế một hệ thống khai báo, câu hỏi đúng không phải là “solver có được tự do hay không?” mà là “solver được tự do trong phạm vi nào, và hệ thống cần bảo đảm điều gì khi quá trình tìm kiếm dừng lại?”. Trả lời rõ hai phần này giúp tận dụng khả năng của engine mà vẫn giữ được tính đúng đắn, khả năng giải thích và kỳ vọng của ứng dụng.
