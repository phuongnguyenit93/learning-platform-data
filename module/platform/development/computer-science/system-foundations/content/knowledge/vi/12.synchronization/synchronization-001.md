# Vùng tới hạn, điều kiện tranh chấp và bất biến của dữ liệu dùng chung

Trong module **Computer Science System Foundations**, phần **Đồng bộ** giúp người học hiểu cách các tiến trình và luồng phối hợp khi cùng sử dụng tài nguyên. Kiến thức này nối các cơ chế của hệ điều hành với những vấn đề rộng hơn về hiệu năng, độ tin cậy và hệ thống phân tán. Một chương trình có nhiều luồng có thể chạy nhanh hơn, nhưng khi các luồng cùng đọc hoặc thay đổi một trạng thái, thứ tự thực thi có thể làm kết quả sai lệch.

Để thiết kế chương trình đồng thời an toàn, cần trả lời ba câu hỏi: dữ liệu nào đang được chia sẻ, thao tác nào có thể tranh chấp dữ liệu đó, và tính chất nào của dữ liệu phải luôn được bảo toàn. **Vùng tới hạn** xác định phần thao tác cần được bảo vệ; **điều kiện tranh chấp** giải thích vì sao kết quả có thể phụ thuộc vào lịch thực thi; còn **bất biến** cho biết trạng thái hợp lệ của dữ liệu phải thỏa mãn điều gì.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện dữ liệu dùng chung giữa các luồng hoặc tiến trình.
- Giải thích cách xen kẽ thao tác tạo ra điều kiện tranh chấp và kết quả không xác định trước.
- Phân biệt điều kiện tranh chấp với data race trong ngữ cảnh của ngôn ngữ lập trình.
- Xác định vùng tới hạn dựa trên thao tác cần được thực hiện như một đơn vị nhất quán.
- Phát biểu bất biến của dữ liệu và chọn phạm vi đồng bộ đủ để bảo vệ bất biến đó.
- Đánh giá giải pháp đồng bộ theo tính an toàn, khả năng tiến triển và chi phí thực thi.

## 1. Dữ liệu dùng chung và sự xen kẽ thao tác

Một dữ liệu được xem là **dùng chung** khi nhiều luồng hoặc tiến trình có thể truy cập cùng một đối tượng hoặc cùng một trạng thái. Ví dụ thường gặp là bộ đếm yêu cầu, số dư tài khoản, hàng đợi công việc, bảng trạng thái kết nối hoặc cấu trúc dữ liệu lưu trong bộ nhớ dùng chung. Tài nguyên dùng chung cũng có thể là tệp, thiết bị hay một dịch vụ mà nhiều thành phần cùng gửi yêu cầu cập nhật.

Nếu các thao tác chỉ đọc dữ liệu bất biến, hoặc mỗi luồng làm việc trên vùng dữ liệu độc lập, chúng thường không cần tranh chấp quyền cập nhật. Vấn đề xuất hiện khi một luồng đang đọc hoặc thay đổi trạng thái mà luồng khác cũng có thể truy cập trạng thái đó. Hệ điều hành và bộ xử lý quyết định luồng nào được chạy tại từng thời điểm. Các thao tác của nhiều luồng vì vậy có thể xen kẽ nhau; trên nhiều lõi, chúng còn có thể thực thi đồng thời.

Không nên suy luận rằng một câu lệnh trong mã nguồn luôn là một thao tác không thể bị chen ngang. Chẳng hạn, biểu thức `counter++` thường được triển khai thành nhiều bước ở mức máy: đọc giá trị, tính giá trị mới rồi ghi lại. Nếu hai luồng cùng thực hiện chuỗi bước này, chúng có thể đọc cùng một giá trị cũ và ghi đè kết quả của nhau.

Xét bộ đếm ban đầu bằng `0`. Hai luồng A và B đều muốn tăng bộ đếm một đơn vị:

```text
Luồng A                 Luồng B                 counter
--------------------------------------------------------
đọc counter = 0                                 0
                        đọc counter = 0          0
tính giá trị mới = 1                             0
                        tính giá trị mới = 1     0
ghi counter = 1                                 1
                        ghi counter = 1          1
```

Chương trình mong đợi giá trị cuối là `2`, nhưng kết quả thực tế là `1`. Một lần cập nhật đã bị mất vì cả hai luồng đều dựa trên cùng giá trị cũ. Đây là ví dụ về **lost update** (mất cập nhật).

Sự xen kẽ trên vẫn có thể xảy ra khi chỉ có một lõi CPU: hệ điều hành tạm dừng một luồng rồi cho luồng khác chạy. Với nhiều lõi, hai luồng có thể thực sự chạy cùng lúc. Vì vậy, lỗi đồng thời không đòi hỏi hai luồng phải thực thi cùng một thời điểm; chỉ cần thứ tự các bước không được kiểm soát đã đủ tạo ra lỗi.

## 2. Điều kiện tranh chấp và data race

**Điều kiện tranh chấp** (*race condition*) xảy ra khi tính đúng đắn của kết quả phụ thuộc vào thời điểm hoặc thứ tự tương đối của các thao tác đồng thời. Nếu một lịch thực thi tạo ra kết quả khác với lịch khác, trong khi chương trình yêu cầu kết quả phải ổn định, thiết kế đang có điều kiện tranh chấp.

Điều kiện tranh chấp có thể xuất hiện trong nhiều tình huống:

- Hai luồng cùng tăng hoặc giảm một bộ đếm.
- Một luồng kiểm tra điều kiện rồi cập nhật dữ liệu, trong khi luồng khác thay đổi dữ liệu giữa hai bước.
- Một luồng đọc nhiều trường có quan hệ với nhau trong lúc luồng khác đang cập nhật các trường đó.
- Một luồng kiểm tra trạng thái tài nguyên trước khi sử dụng, nhưng trạng thái đã thay đổi trước khi thao tác sử dụng bắt đầu.

Trong một số ngôn ngữ, **data race** có định nghĩa kỹ thuật hẹp hơn. Ví dụ, trong C++, data race xảy ra khi hai hành động xung đột trên cùng một vị trí nhớ có thể xảy ra đồng thời trong các luồng khác nhau, ít nhất một hành động không nguyên tử, và không hành động nào được sắp thứ tự trước hành động kia bằng quan hệ `happens-before`. Data race trong C++ dẫn đến hành vi không xác định (*undefined behavior*). Điều kiện tranh chấp là khái niệm rộng hơn về lỗi phụ thuộc lịch thực thi; một chương trình có thể có điều kiện tranh chấp ở cấp logic ngay cả khi từng truy cập bộ nhớ riêng lẻ đã được đồng bộ.

Hai khái niệm có liên quan nhưng không đồng nghĩa. Khi phân tích lỗi, cần hỏi cả hai điều: các truy cập bộ nhớ có được đồng bộ đúng theo ngôn ngữ hay không, và chuỗi thao tác có bảo toàn ý nghĩa nghiệp vụ của dữ liệu hay không.

## 3. Vùng tới hạn là gì?

**Vùng tới hạn** (*critical section*) là đoạn chương trình truy cập hoặc thay đổi dữ liệu dùng chung mà tại một thời điểm chỉ một luồng được phép thực hiện đối với cùng tài nguyên được bảo vệ. Mục tiêu là ngăn các thao tác xung đột xen vào nhau theo cách làm hỏng trạng thái chung.

Một vùng tới hạn thường có ba phần về mặt logic:

1. **Vào vùng tới hạn:** lấy quyền truy cập tài nguyên, chẳng hạn khóa một mutex.
2. **Thực hiện thao tác:** đọc, kiểm tra và cập nhật dữ liệu theo đúng quy tắc.
3. **Rời vùng tới hạn:** giải phóng quyền truy cập để luồng khác có thể tiếp tục.

Ví dụ sau dùng mutex trong C++ để bảo vệ thao tác chuyển tiền giữa hai tài khoản:

```cpp
#include <mutex>

struct Account {
    long long balance;
};

std::mutex ledger_mutex;

bool transfer(Account& from, Account& to, long long amount) {
    if (amount <= 0) {
        return false;
    }

    // Toàn bộ kiểm tra và cập nhật sổ cái dùng chung nằm trong vùng tới hạn.
    std::lock_guard<std::mutex> lock(ledger_mutex);

    if (from.balance < amount) {
        return false;
    }

    from.balance -= amount;
    to.balance += amount;
    return true;
}
```

`std::lock_guard` lấy khóa khi được tạo và tự giải phóng khóa khi biến rời khỏi phạm vi, kể cả khi hàm kết thúc sớm. Điều này giảm nguy cơ quên mở khóa ở nhánh lỗi. Ví dụ giả định mọi thao tác đọc hoặc ghi các số dư thuộc sổ cái đều tuân theo cùng quy tắc khóa `ledger_mutex`; nếu một đoạn mã khác truy cập trực tiếp mà không lấy khóa, cơ chế bảo vệ sẽ không còn đầy đủ.

Phần quan trọng của ví dụ không chỉ là hai câu lệnh trừ và cộng. Kiểm tra số dư, trừ tiền ở tài khoản nguồn và cộng tiền ở tài khoản đích phải được bảo vệ như một thao tác thống nhất. Nếu chỉ khóa từng câu lệnh cập nhật, luồng khác có thể quan sát trạng thái ở giữa giao dịch hoặc đưa ra quyết định dựa trên dữ liệu vừa thay đổi.

## 4. Bất biến của dữ liệu dùng chung

**Bất biến** (*invariant*) là một thuộc tính logic phải đúng đối với mọi trạng thái hợp lệ của một đối tượng hoặc hệ thống. Bất biến giúp chuyển yêu cầu nghiệp vụ thành điều kiện cụ thể để thiết kế và kiểm tra đồng bộ.

Ví dụ với hệ thống tài khoản:

- Số dư của mỗi tài khoản không được âm.
- Tổng số tiền trong sổ cái phải được bảo toàn khi chuyển tiền giữa các tài khoản.
- Một giao dịch chuyển tiền hợp lệ phải trừ ở tài khoản nguồn đúng bằng số tiền cộng vào tài khoản đích.

Với hàng đợi dạng vòng, một bất biến có thể mô tả quan hệ giữa vị trí đầu, vị trí cuối và số phần tử đang có. Với cấu trúc danh sách liên kết, bất biến có thể yêu cầu mọi nút ngoài nút cuối phải trỏ đến nút kế tiếp hợp lệ. Với bộ đếm, bất biến có thể yêu cầu giá trị bằng tổng số công việc đã hoàn tất trừ số công việc đã hủy.

Xét thao tác chuyển tiền. Nếu tổng số dư ban đầu là:

\[
T = B_{nguồn} + B_{đích} + B_{các\ tài\ khoản\ khác}
\]

thì sau một giao dịch chuyển số tiền `x`, tổng vẫn phải bằng `T`:

\[
(B_{nguồn} - x) + (B_{đích} + x) + B_{các\ tài\ khoản\ khác} = T
\]

Trong lúc hàm thực hiện, sau câu lệnh trừ tiền nhưng trước câu lệnh cộng tiền, tổng số dư tạm thời chưa được bảo toàn. Điều này có thể chấp nhận nếu trạng thái trung gian được che chắn trong vùng tới hạn và mọi luồng quan sát sổ cái đều tuân thủ cùng cơ chế khóa. Bất biến cần được khôi phục trước khi thao tác hoàn tất và trạng thái được công bố cho luồng khác.

Từ đó có một nguyên tắc quan trọng: **xác định vùng tới hạn bằng bất biến cần bảo vệ, không chỉ bằng từng dòng lệnh ghi dữ liệu**. Nếu một thao tác cần nhiều bước để chuyển từ trạng thái hợp lệ này sang trạng thái hợp lệ khác, các bước đó thường phải nằm trong cùng một vùng tới hạn.

## 5. Các yêu cầu của cơ chế loại trừ tương hỗ

Một giải pháp vùng tới hạn thường được đánh giá qua ba yêu cầu cơ bản:

### Loại trừ tương hỗ (mutual exclusion)

Không có hai luồng cùng lúc ở trong vùng tới hạn bảo vệ cùng một tài nguyên. Nếu luồng A đang cập nhật sổ cái dưới một mutex, luồng B muốn thực hiện thao tác xung đột phải chờ cho đến khi khóa được giải phóng.

### Tiến triển (progress)

Nếu không có luồng nào ở trong vùng tới hạn và có các luồng muốn vào, việc chọn luồng tiếp theo không được bị trì hoãn vô hạn bởi những luồng không tham gia quyết định đó. Yêu cầu này giúp tránh tình trạng hệ thống đứng yên dù tài nguyên đang rảnh.

### Chờ đợi có giới hạn (bounded waiting)

Sau khi một luồng yêu cầu vào vùng tới hạn, phải có giới hạn cho số lần các luồng khác được vào trước nó. Yêu cầu này nhằm tránh một luồng bị bỏ đói vô thời hạn. Không phải mọi mutex thông dụng đều cam kết thứ tự công bằng tuyệt đối; khi tính công bằng là yêu cầu của hệ thống, cần kiểm tra bảo đảm cụ thể của cơ chế đồng bộ được chọn.

Loại trừ tương hỗ chủ yếu bảo vệ **tính an toàn** (*safety*): hệ thống không đi vào trạng thái sai. Tiến triển và chờ đợi có giới hạn liên quan đến **khả năng tiến triển** (*liveness*): các luồng có thể tiếp tục hoàn thành công việc. Một chương trình có thể không làm hỏng dữ liệu nhưng vẫn kém hữu ích nếu các luồng phải chờ quá lâu hoặc bị bỏ đói.

## 6. Chọn phạm vi vùng tới hạn

Phạm vi vùng tới hạn cần đủ rộng để bảo vệ toàn bộ thao tác duy trì bất biến, nhưng không nên giữ khóa lâu hơn mức cần thiết. Phạm vi quá hẹp có thể để lộ trạng thái trung gian hoặc cho phép hai thao tác xung đột xen vào nhau. Phạm vi quá rộng làm giảm khả năng chạy song song vì nhiều luồng phải chờ dù chúng đang xử lý dữ liệu độc lập.

Khi xác định phạm vi khóa, hãy lần theo quan hệ dữ liệu:

1. Xác định các trường hoặc đối tượng cùng tạo nên một trạng thái logic.
2. Liệt kê thao tác đọc, kiểm tra và ghi có thể tác động đến trạng thái đó.
3. Xác định thời điểm bất biến có thể tạm thời bị phá vỡ và thời điểm nó phải được khôi phục.
4. Bảo vệ toàn bộ chuỗi thao tác cần thiết bằng cùng một quy tắc đồng bộ.
5. Bảo đảm các luồng đọc cũng tuân thủ quy tắc nếu chúng cần nhìn thấy một trạng thái nhất quán.

Ví dụ, nếu một luồng đọc đồng thời hai số dư để hiển thị tổng tài sản, luồng đọc cũng cần lấy `ledger_mutex`. Nếu không, nó có thể đọc số dư nguồn sau khi đã trừ nhưng đọc số dư đích trước khi được cộng, từ đó hiển thị một tổng tạm thời sai lệch.

Với dữ liệu độc lập, có thể dùng các khóa riêng để tăng mức song song. Tuy nhiên, nếu một thao tác liên quan đến nhiều đối tượng, thiết kế phải bảo vệ được bất biến xuyên suốt các đối tượng đó. Việc dùng nhiều khóa còn cần một quy tắc lấy khóa nhất quán để tránh deadlock; đây là vấn đề cần được xem xét cùng với phạm vi vùng tới hạn.

## 7. Những cách xử lý dễ gây lỗi

**Chỉ khóa câu lệnh ghi.** Một thao tác gồm kiểm tra rồi cập nhật có thể bị luồng khác thay đổi dữ liệu ở giữa. Hãy bảo vệ toàn bộ chuỗi cần thiết để quyết định và cập nhật dựa trên cùng một trạng thái.

**Chỉ khóa phía ghi, bỏ qua phía đọc.** Luồng đọc không khóa vẫn có thể đọc trúng trạng thái trung gian hoặc tạo data race. Mọi đường truy cập đến dữ liệu được bảo vệ cần tuân thủ cùng một quy ước.

**Dùng biến atomic cho một bất biến gồm nhiều trường.** Atomic có thể bảo đảm một phép toán trên một biến riêng lẻ là nguyên tử theo mô hình bộ nhớ của ngôn ngữ. Nó không tự động biến nhiều thao tác trên nhiều trường thành một giao dịch thống nhất. Khi bất biến liên quan đến nhiều giá trị, cần một cơ chế bảo vệ toàn bộ quan hệ đó.

**Dựa vào thời gian chờ hoặc độ trễ để tránh tranh chấp.** Thêm `sleep`, trì hoãn hoặc giả định một luồng sẽ chạy xong trước luồng khác không tạo ra bảo đảm đồng bộ. Lịch thực thi thay đổi theo tải hệ thống, số lõi và nhiều yếu tố khác.

**Giữ khóa trong lúc làm việc không liên quan.** Gọi dịch vụ bên ngoài, chờ nhập xuất hoặc thực hiện tính toán dài trong vùng tới hạn có thể khiến các luồng khác bị chặn lâu. Hãy đưa phần không cần truy cập trạng thái chung ra ngoài vùng khóa khi việc đó vẫn giữ được bất biến.

## 8. Quy trình phân tích một tình huống đồng thời

Khi gặp một cấu trúc dữ liệu hoặc thao tác có nhiều luồng cùng sử dụng, có thể phân tích theo trình tự sau:

1. **Tìm trạng thái dùng chung:** xác định biến, cấu trúc, tệp hoặc tài nguyên mà nhiều luồng có thể truy cập.
2. **Phát biểu bất biến:** mô tả bằng câu hoặc biểu thức điều gì phải đúng sau mỗi thao tác hoàn chỉnh.
3. **Tìm chuỗi thao tác liên quan:** xác định những lần đọc, kiểm tra và ghi cùng tham gia duy trì bất biến.
4. **Thử xen kẽ thao tác:** giả sử một luồng bị tạm dừng sau mỗi bước và luồng khác chạy tiếp; kiểm tra xem trạng thái hoặc quyết định có thể sai hay không.
5. **Đặt ranh giới vùng tới hạn:** bảo vệ chuỗi thao tác cần được thực hiện nhất quán bằng mutex, semaphore hoặc cơ chế phù hợp khác.
6. **Kiểm tra mọi đường truy cập:** bảo đảm cả thao tác đọc lẫn ghi liên quan đều tuân thủ quy tắc đồng bộ.
7. **Đánh giá tiến triển:** xem xét thời gian giữ khóa, khả năng bỏ đói, deadlock và mức độ tranh chấp tài nguyên.

Kiểm thử với nhiều luồng và tải cao có thể giúp phát hiện lỗi, nhưng việc kiểm thử không chứng minh rằng mọi lịch thực thi đều an toàn. Lập luận dựa trên bất biến và quy tắc đồng bộ vẫn là nền tảng để đánh giá tính đúng đắn.

## Ghi nhớ

Điều kiện tranh chấp xuất hiện khi kết quả phụ thuộc vào thứ tự thực thi của các thao tác đồng thời. Vùng tới hạn kiểm soát quyền truy cập vào phần trạng thái dùng chung cần được cập nhật nhất quán. Bất biến xác định trạng thái nào được xem là hợp lệ và giúp quyết định chính xác thao tác nào phải được bảo vệ cùng nhau. Khi ba khái niệm này được xác định rõ, việc chọn cơ chế đồng bộ trở nên có căn cứ hơn và có thể cân bằng giữa tính đúng đắn với hiệu năng.
