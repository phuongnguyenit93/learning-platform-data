# Luồng người dùng, luồng nhân và các mô hình ánh xạ

Một tiến trình có thể thực hiện nhiều công việc gần như đồng thời: giao diện tiếp tục phản hồi trong khi chương trình tải dữ liệu, một máy chủ xử lý nhiều yêu cầu, hoặc một ứng dụng tính toán trên nhiều lõi CPU. Để tổ chức các hoạt động đó, hệ điều hành và thư viện chạy sử dụng **luồng** (*thread*).

Có hai cách nhìn quan trọng về luồng. **Luồng người dùng** (*user-level thread*) được thư viện hoặc môi trường chạy quản lý trong không gian người dùng. **Luồng nhân** (*kernel-level thread*) được kernel nhận diện và quản lý như một đơn vị thực thi có thể lập lịch. Hai loại luồng có thể được kết hợp theo nhiều mô hình ánh xạ; cách kết hợp quyết định khả năng chạy song song, ảnh hưởng của thao tác chặn và chi phí quản lý luồng.

Chủ đề này kết nối khái niệm tiến trình với bộ lập lịch CPU. Hiểu mô hình ánh xạ giúp giải thích vì sao một số chương trình có thể tạo rất nhiều tác vụ nhẹ, vì sao một lời gọi hệ thống chặn có thể ảnh hưởng đến các luồng khác, và vì sao số lượng luồng mà ứng dụng tạo ra không nhất thiết bằng số luồng kernel đang tồn tại.

## 1. Nhắc lại: tiến trình và luồng

**Tiến trình** (*process*) là môi trường thực thi được hệ điều hành quản lý, thường có không gian địa chỉ và các tài nguyên như tệp đang mở, socket, thư mục làm việc và thông tin bảo mật. **Luồng** là một luồng điều khiển thực thi bên trong tiến trình.

Các luồng thuộc cùng một tiến trình thường chia sẻ:

- Mã chương trình và vùng dữ liệu toàn cục.
- Heap và các vùng nhớ được ánh xạ chung.
- Tài nguyên cấp tiến trình như bảng tệp đang mở hoặc socket, tùy hệ điều hành.

Mỗi luồng cần trạng thái thực thi riêng:

- Bộ đếm chương trình (*program counter*) hoặc vị trí lệnh tiếp theo.
- Bộ thanh ghi CPU và cờ trạng thái.
- Ngăn xếp (*stack*) riêng để lưu biến cục bộ, tham số và địa chỉ trả về.
- Trạng thái lập lịch, mức ưu tiên và thông tin đồng bộ liên quan.

Ví dụ, một ứng dụng máy tính có thể dùng một luồng xử lý giao diện và một luồng tải dữ liệu. Hai luồng cùng truy cập dữ liệu của ứng dụng, nhưng mỗi luồng có vị trí thực thi và ngăn xếp riêng. Vì chúng chia sẻ bộ nhớ, chương trình phải phối hợp truy cập dữ liệu dùng chung bằng mutex, semaphore, biến điều kiện hoặc cơ chế đồng bộ phù hợp.

## 2. Luồng người dùng (ULT)

**Luồng người dùng** (*user-level thread – ULT*) là luồng được quản lý bởi thư viện luồng hoặc runtime trong không gian người dùng. Thư viện có thể tạo, hủy, chuyển đổi và lập lịch các ULT mà không cần yêu cầu kernel tạo một đối tượng luồng kernel riêng cho từng ULT.

Kernel thường không nhìn thấy từng ULT. Từ góc nhìn kernel, nó chỉ thấy một hoặc một số luồng kernel đang thực thi mã của tiến trình. Khi thư viện chuyển từ ULT A sang ULT B trên cùng một luồng kernel, việc lưu và khôi phục ngữ cảnh ULT có thể diễn ra hoàn toàn trong không gian người dùng.

Một thư viện ULT thường phải quản lý:

- Ngữ cảnh CPU cần thiết để tạm dừng và tiếp tục từng ULT.
- Stack và trạng thái của mỗi ULT.
- Hàng đợi ULT sẵn sàng, đang chờ hoặc đã kết thúc.
- Chính sách chọn ULT tiếp theo.
- Các cơ chế đồng bộ và cách phối hợp với thao tác vào/ra.

### Ưu điểm của ULT

- **Tạo và kết thúc nhanh:** thư viện có thể quản lý nhiều thao tác mà không phải tạo một luồng kernel tương ứng cho mỗi thao tác.
- **Chuyển đổi có thể nhẹ:** chuyển giữa hai ULT chạy trên cùng một luồng kernel thường tránh được một lần chuyển ngữ cảnh do kernel lập lịch giữa hai luồng kernel.
- **Kiểm soát chính sách:** runtime có thể chọn cách lập lịch phù hợp với ứng dụng, chẳng hạn ưu tiên tác vụ tương tác hoặc chia thời gian cho các tác vụ nhỏ.
- **Có thể hỗ trợ số lượng lớn tác vụ:** mỗi ULT thường có cấu trúc quản lý và stack riêng, nhưng chi phí có thể thấp hơn việc tạo một luồng kernel đầy đủ cho từng tác vụ.

### Hạn chế của ULT

- **Kernel không lập lịch riêng từng ULT:** kernel chỉ phân phối CPU cho luồng kernel bên dưới. Nếu một tiến trình chỉ có một luồng kernel, các ULT của nó không thể chạy song song trên nhiều lõi CPU.
- **Thao tác chặn có thể chặn cả nhóm:** trong mô hình nhiều ULT cùng chạy trên một KLT, nếu một ULT gọi thao tác hệ thống chặn và KLT bị chặn, các ULT khác trên KLT đó cũng không được chạy trong thời gian chờ.
- **Phối hợp với kernel phức tạp:** thư viện cần xử lý tín hiệu, vào/ra và trạng thái chờ sao cho kernel không làm đình trệ toàn bộ nhóm ULT.
- **Không thể tận dụng song song đa lõi trong mô hình nhiều-một thuần túy:** muốn chạy song song phải có nhiều luồng kernel làm nền hoặc một cơ chế thực thi khác.

Một số runtime khắc phục ảnh hưởng của thao tác chặn bằng I/O bất đồng bộ, thao tác không chặn, hoặc bằng cách có nhiều luồng kernel để chạy các ULT. Những giải pháp này phụ thuộc nền tảng và không làm biến mất mọi chi phí phối hợp.

## 3. Luồng nhân (KLT)

**Luồng nhân** (*kernel-level thread – KLT*) là luồng được kernel quản lý và nhận diện. Kernel duy trì thông tin cần thiết để lập lịch, tạm dừng, tiếp tục và kết thúc luồng. Khi một KLT sẵn sàng chạy, bộ lập lịch kernel có thể chọn nó để thực thi trên một CPU logic.

Trong mô hình KLT, kernel có thể biết từng luồng của tiến trình. Vì thế, nếu một KLT bị chặn do chờ I/O, kernel vẫn có thể lập lịch KLT khác thuộc cùng tiến trình nếu luồng đó đang sẵn sàng.

### Ưu điểm của KLT

- **Lập lịch độc lập:** kernel có thể chọn từng KLT mà không phụ thuộc một bộ lập lịch ULT duy nhất trong tiến trình.
- **Hỗ trợ chạy song song:** nhiều KLT của cùng tiến trình có thể chạy đồng thời trên nhiều lõi CPU nếu hệ thống có tài nguyên và lịch phù hợp.
- **Chặn cục bộ:** một KLT chờ thao tác vào/ra không nhất thiết ngăn các KLT khác của tiến trình tiếp tục chạy.
- **Tích hợp với cơ chế hệ điều hành:** kernel có thể áp dụng độ ưu tiên, chính sách lập lịch, tín hiệu và thống kê cho từng KLT.

### Hạn chế của KLT

- Tạo và hủy luồng thường cần kernel tham gia, nên có chi phí quản lý lớn hơn chuyển ULT thuần trong không gian người dùng.
- Mỗi KLT cần tài nguyên kernel và tài nguyên thực thi như stack; tạo quá nhiều KLT có thể tăng bộ nhớ, chi phí lập lịch và tranh chấp CPU.
- Chuyển ngữ cảnh giữa các KLT thường cần đi qua kernel và có thể làm tăng chi phí so với chuyển giữa các ULT trên cùng một KLT.

Trên Linux hiện đại, mô hình luồng phổ biến của thư viện pthreads là một-một: mỗi luồng POSIX được ánh xạ tới một luồng kernel. Kernel Linux lập lịch các thực thể luồng đó. Trên hệ điều hành khác, cách tổ chức nội bộ có thể khác dù ứng dụng dùng API luồng tương tự.

## 4. Các mô hình ánh xạ ULT và KLT

Một chương trình có thể có nhiều ULT, nhiều KLT hoặc cả hai. **Mô hình ánh xạ** mô tả cách các ULT được ghép với KLT để thực thi.

### 4.1. Mô hình nhiều-một (Many-to-One)

Nhiều ULT được ánh xạ lên một KLT:

    ULT A ─┐
    ULT B ─┼────> KLT 1 ─────> CPU
    ULT C ─┘

Thư viện ULT tự chọn luồng nào chạy trên KLT duy nhất đó. Việc chuyển giữa ULT có thể nhanh vì thư viện tự lưu và khôi phục ngữ cảnh.

**Ưu điểm:**

- Quản lý ULT đơn giản ở tầng người dùng.
- Chuyển đổi ULT có thể không cần kernel tham gia.
- Có thể tạo nhiều ULT với chi phí thấp.

**Hạn chế:**

- Chỉ có một KLT nên tại một thời điểm chỉ một ULT trong nhóm thực thi trên CPU; mô hình này không tận dụng chạy song song trên nhiều lõi.
- Nếu một ULT thực hiện system call chặn làm KLT bị chặn, các ULT khác cùng dựa vào KLT đó cũng không thể chạy.
- Kernel không thể lập lịch độc lập hoặc phân phối riêng từng ULT.

Mô hình nhiều-một phù hợp với môi trường mà tác vụ chủ yếu không chặn hoặc runtime kiểm soát được việc chờ. Nó không phù hợp khi một thao tác chặn có thể giữ KLT duy nhất trong thời gian dài.

### 4.2. Mô hình một-một (One-to-One)

Mỗi ULT được ánh xạ tới một KLT:

    ULT A ─────> KLT 1 ─────> CPU 1
    ULT B ─────> KLT 2 ─────> CPU 2
    ULT C ─────> KLT 3 ─────> CPU 3

Trong sơ đồ, ba KLT có thể được lập lịch trên ba CPU logic nếu máy có đủ lõi hoặc CPU logic và không bị giới hạn bởi chính sách khác. Đây là khả năng chạy song song; việc thực tế có chạy đồng thời hay không vẫn phụ thuộc tải và bộ lập lịch.

**Ưu điểm:**

- Một KLT bị chặn không nhất thiết làm dừng các KLT khác.
- Kernel lập lịch từng luồng và có thể phân phối chúng trên nhiều lõi.
- Mô hình tương đối trực tiếp, dễ tích hợp với API và cơ chế quản lý luồng của hệ điều hành.

**Hạn chế:**

- Tạo nhiều luồng đồng nghĩa tạo nhiều KLT, tăng chi phí kernel và bộ nhớ.
- Số lượng luồng quá lớn có thể gây tranh chấp, chuyển ngữ cảnh thường xuyên và giảm hiệu năng.
- Ứng dụng phải chú ý đồng bộ dữ liệu dùng chung vì nhiều KLT có thể thực sự chạy đồng thời.

Mô hình một-một được dùng rộng rãi trong các hệ điều hành hiện đại. Ví dụ, Linux với NPTL ánh xạ các luồng pthreads theo mô hình một-một.

### 4.3. Mô hình nhiều-nhiều (Many-to-Many)

Nhiều ULT được phân phối trên một tập KLT có số lượng nhỏ hơn hoặc bằng số ULT:

    ULT A ─┐        ┌────> KLT 1 ─────> CPU 1
    ULT B ─┼────────┤
    ULT C ─┤        └────> KLT 2 ─────> CPU 2
    ULT D ─┘

Runtime chọn ULT nào chạy trên từng KLT. Kernel lập lịch các KLT, còn runtime quản lý các ULT và ghép chúng vào những KLT sẵn có. Nếu có nhiều KLT, nhiều ULT có thể chạy song song; nếu một KLT bị chặn, ULT khác vẫn có thể được chạy trên KLT khác còn hoạt động.

**Ưu điểm:**

- Có thể quản lý số lượng ULT lớn mà không cần tạo một KLT cho mỗi ULT.
- Có thể khai thác nhiều lõi CPU thông qua nhiều KLT.
- Runtime kiểm soát lịch ULT, trong khi kernel vẫn phân phối KLT trên CPU.
- Có thể giảm ảnh hưởng của một KLT bị chặn nếu còn KLT khác để chạy ULT.

**Hạn chế:**

- Runtime và kernel phải phối hợp phức tạp hơn.
- Cần xử lý việc ULT chờ, KLT bị chặn, đánh thức và phân phối lại công việc.
- Khó thiết kế, gỡ lỗi và dự đoán hiệu năng hơn mô hình một-một đơn giản.

Một số thiết kế lịch sử sử dụng cơ chế như *scheduler activations* để kernel thông báo cho runtime về sự kiện lập lịch và chặn. Các hệ thống hiện đại có thể dùng cơ chế khác; không nên xem scheduler activations là thành phần bắt buộc của mọi triển khai M:N.

### 4.4. Mô hình hai tầng (Two-Level Model)

Mô hình hai tầng là biến thể của nhiều-nhiều, cho phép một số ULT được **gắn cố định** (*bound*) với một KLT cụ thể, trong khi các ULT còn lại được lập lịch linh hoạt trên tập KLT dùng chung.

    ULT A ═════> KLT 1 ─────> CPU 1    (gắn cố định)

    ULT B ─┐
    ULT C ─┼────> KLT 2 ─────> CPU 2    (lập lịch dùng chung)
    ULT D ─┘

Gắn cố định có thể hữu ích khi một luồng cần định danh kernel ổn định, tương tác với một API hệ điều hành cụ thể hoặc cần được lập lịch độc lập. Các ULT khác vẫn được multiplex trên những KLT còn lại.

Mô hình hai tầng không phải là một kiến trúc hoàn toàn tách biệt khỏi nhiều-nhiều; nó bổ sung lựa chọn ánh xạ cố định cho một số luồng. Mức hỗ trợ phụ thuộc thư viện và hệ điều hành.

## 5. Bảng so sánh các mô hình ánh xạ

| Mô hình | Quan hệ ULT : KLT | Chạy song song trên nhiều lõi | Khi một luồng bị chặn | Chi phí và độ phức tạp |
|---|---|---|---|---|
| Nhiều-một | Nhiều ULT trên một KLT | Không qua KLT duy nhất | Có thể chặn toàn bộ ULT trên KLT đó | ULT nhẹ; hạn chế lớn về chặn và song song |
| Một-một | Mỗi ULT có một KLT | Có thể | KLT khác vẫn có thể chạy | Kernel quản lý nhiều KLT; chi phí cao hơn khi số luồng lớn |
| Nhiều-nhiều | Nhiều ULT trên một nhóm KLT | Có thể nếu có nhiều KLT | ULT khác có thể chạy trên KLT còn hoạt động | Linh hoạt nhưng runtime và kernel phối hợp phức tạp |
| Hai tầng | Nhiều-nhiều, có thể gắn một số ULT với KLT | Có thể | Phụ thuộc KLT được gắn và nhóm KLT dùng chung | Linh hoạt hơn nhưng quản lý ánh xạ phức tạp |

Không có mô hình luôn tốt nhất cho mọi chương trình. Lựa chọn phụ thuộc số lượng tác vụ, đặc điểm vào/ra, nhu cầu chạy song song, tài nguyên máy và khả năng của runtime.

## 6. Điều gì xảy ra khi một luồng thực hiện thao tác chặn?

Một điểm khác biệt quan trọng giữa các mô hình là cách chúng phản ứng khi một luồng chờ. Giả sử tiến trình có ba tác vụ A, B và C. Tác vụ A yêu cầu đọc dữ liệu từ đĩa và lời gọi đọc chặn cho đến khi dữ liệu sẵn sàng.

### Với nhiều-một

Nếu A đang chạy trên KLT duy nhất và system call làm KLT bị chặn, kernel không còn KLT nào của tiến trình để chạy B hoặc C. Dù B và C đang ở trạng thái sẵn sàng trong hàng đợi của thư viện, chúng vẫn phải đợi KLT duy nhất được đánh thức.

### Với một-một

Nếu A có KLT riêng và KLT đó bị chặn, kernel có thể tiếp tục lập lịch KLT của B hoặc C. Tác vụ bị chặn không nhất thiết ngăn các luồng khác của cùng tiến trình chạy.

### Với nhiều-nhiều

Nếu A làm KLT đang phục vụ nó bị chặn, runtime có thể phân phối ULT khác lên KLT còn hoạt động. Nếu nền tảng có cơ chế nhận biết và xử lý sự kiện chặn, runtime có thể điều chỉnh số KLT hoặc cách lập lịch. Hiệu quả phụ thuộc cách runtime phối hợp với kernel và loại thao tác I/O.

Điều này cũng giải thích vì sao nhiều runtime hiện đại sử dụng I/O bất đồng bộ hoặc cơ chế poller. Thay vì giữ một luồng kernel trong trạng thái chờ cho mỗi thao tác, runtime đăng ký sự kiện và tiếp tục chạy tác vụ khác. Khi dữ liệu sẵn sàng, runtime đánh thức tác vụ tương ứng.

## 7. Concurrency và parallelism

Hai khái niệm thường đi cùng luồng nhưng không đồng nghĩa:

- **Concurrency (đồng thời):** nhiều tác vụ có tiến độ thực thi xen kẽ trong cùng khoảng thời gian. Một CPU đơn lõi vẫn có thể tạo concurrency bằng cách luân phiên tác vụ.
- **Parallelism (song song):** nhiều tác vụ thực sự thực thi cùng thời điểm trên các lõi CPU khác nhau.

Ví dụ, một lõi CPU có thể luân phiên A, B, C theo lát thời gian. Người dùng thấy các tác vụ cùng tiến triển, nhưng tại một thời điểm chỉ một tác vụ được thực thi trên lõi đó. Trên máy có nhiều lõi, A có thể chạy trên lõi 1 trong khi B chạy trên lõi 2.

Mô hình nhiều-một có thể hỗ trợ concurrency giữa ULT nhờ chuyển đổi trong thư viện, nhưng một KLT duy nhất không thể thực thi nhiều ULT song song. Mô hình một-một và nhiều-nhiều có thể tận dụng nhiều lõi nếu có nhiều KLT và tác vụ thực sự sẵn sàng.

Ngay cả khi có nhiều luồng, tốc độ không nhất thiết tăng tuyến tính theo số lõi. Các luồng có thể tranh chấp khóa, cache, băng thông bộ nhớ hoặc tài nguyên I/O. Công việc tuần tự và chi phí phối hợp cũng giới hạn mức tăng tốc.

## 8. Ví dụ từ các runtime phổ biến

Tên API không luôn cho biết mô hình ánh xạ bên dưới. Cần phân biệt giao diện mà lập trình viên gọi với cách runtime và kernel thực thi.

### Pthreads trên Linux

Pthreads là API luồng theo chuẩn POSIX. Chuẩn POSIX định nghĩa hành vi API chứ không bắt buộc mọi hệ điều hành dùng cùng một mô hình ánh xạ. Trên Linux hiện đại, thư viện pthreads thường dùng NPTL với mô hình một-một: mỗi pthread tương ứng với một thực thể luồng kernel có thể được kernel lập lịch.

### Goroutine trong Go

Go cung cấp goroutine để biểu diễn các tác vụ đồng thời nhẹ. Go runtime lập lịch nhiều goroutine lên một tập luồng hệ điều hành. Đây là cách ánh xạ kiểu M:N ở mức khái niệm, thường được mô tả bằng các thành phần G (goroutine), M (OS thread) và P (quyền thực thi logic cần để chạy Go code).

Không nên đồng nhất goroutine với ULT cổ điển trong mọi chi tiết. Runtime Go có bộ lập lịch, cơ chế xử lý system call, network poller và quy tắc riêng để tránh một thao tác chặn làm dừng toàn bộ tiến trình. Một số lời gọi hệ thống hoặc thao tác cũ có thể khiến một M bị chặn; runtime có thể dùng M khác để tiếp tục chạy goroutine nếu còn P và tài nguyên phù hợp.

### Virtual thread trong Java

Các virtual thread hiện đại của Java được runtime JVM lập lịch trên các platform thread, tức các luồng hệ điều hành. Nhiều virtual thread có thể được multiplex trên số lượng platform thread nhỏ hơn, nên mô hình này cũng gần với ánh xạ nhiều-nhiều. Chi tiết ghim (*pinning*) hoặc khả năng nhường carrier thread phụ thuộc phiên bản JVM, loại thao tác và cấu hình.

Các ví dụ trên cho thấy một ứng dụng có thể cung cấp API luồng ở mức ngôn ngữ hoặc runtime, còn việc ánh xạ xuống kernel được thực hiện ở tầng thấp hơn.

## 9. Lập lịch ở tầng người dùng và tầng kernel

Trong hệ thống có cả ULT và KLT, có thể tồn tại hai tầng quyết định:

1. **Bộ lập lịch người dùng:** chọn ULT nào sẽ chạy trên một KLT có sẵn. Nó biết các tác vụ logic của ứng dụng, trạng thái chờ theo mô hình runtime và có thể tối ưu theo đặc điểm công việc.
2. **Bộ lập lịch kernel:** chọn KLT nào được chạy trên CPU logic. Nó quản lý tài nguyên toàn hệ thống và cân bằng các luồng kernel từ nhiều tiến trình.

Hai tầng có mục tiêu khác nhau. Runtime có thể quyết định goroutine nào cần chạy tiếp, nhưng kernel mới quyết định luồng hệ điều hành nào được cấp CPU. Một ULT có thể sẵn sàng ở tầng runtime nhưng chưa được chạy vì KLT chứa nó chưa được kernel cấp CPU.

Điều này cũng tạo ra bài toán phối hợp: nếu runtime nghĩ KLT đang rảnh nhưng kernel đang chặn KLT đó, hoặc nếu runtime tạo quá nhiều KLT, hiệu năng có thể giảm. Runtime cần quan sát sự kiện, quản lý hàng đợi và chọn số lượng KLT hợp lý.

## 10. Đồng bộ khi nhiều luồng chia sẻ dữ liệu

Các luồng trong cùng tiến trình thường chia sẻ vùng dữ liệu và heap. Khi nhiều luồng truy cập cùng một biến, thứ tự thực thi có thể ảnh hưởng kết quả. Đây là nguồn gốc của **race condition**.

Ví dụ, biến counter ban đầu bằng 0. Hai luồng cùng thực hiện thao tác tăng:

    counter = counter + 1

Ở mức máy, thao tác này có thể gồm đọc giá trị, cộng một và ghi lại. Nếu cả hai luồng cùng đọc 0 trước khi một luồng ghi kết quả, cả hai có thể cùng ghi 1. Kết quả cuối cùng là 1 thay vì 2. Đây là cập nhật bị mất (*lost update*).

Mutex có thể bảo vệ đoạn mã tới hạn:

    lock(mutex)
    counter = counter + 1
    unlock(mutex)

Khi một luồng giữ mutex, luồng khác phải chờ đến khi khóa được mở. Trong mô hình một-một, kernel có thể đưa KLT chờ vào trạng thái ngủ. Trong runtime ULT, việc chờ khóa có thể được runtime quản lý để nhường KLT cho ULT khác. Cách triển khai phụ thuộc thư viện đồng bộ.

Các nguyên tắc cần nhớ:

- Dữ liệu chia sẻ có thể được truy cập từ nhiều luồng và cần có quy tắc đồng bộ.
- Giữ khóa quá lâu làm giảm concurrency và có thể gây nghẽn.
- Khóa lồng nhau không nhất quán có thể dẫn đến deadlock.
- Biến nguyên tử (*atomic*) và cấu trúc dữ liệu đồng thời có thể giảm nhu cầu khóa trong một số trường hợp, nhưng cần hiểu mô hình bộ nhớ của ngôn ngữ và kiến trúc.

## 11. Những nhầm lẫn thường gặp

- **ULT không phải là tiến trình riêng.** ULT thường chia sẻ không gian địa chỉ và tài nguyên của tiến trình chứa nó.
- **KLT không đồng nghĩa với CPU core.** KLT là đơn vị thực thi được kernel lập lịch; một lõi có thể luân phiên nhiều KLT.
- **Nhiều ULT không đồng nghĩa có thể chạy song song.** Mô hình nhiều-một chỉ có một KLT làm nền nên không chạy nhiều ULT đồng thời trên nhiều lõi.
- **Một ULT bị chặn không phải lúc nào cũng chặn mọi luồng khác.** Kết quả phụ thuộc mô hình ánh xạ và cách runtime xử lý thao tác chặn.
- **Pthreads không bắt buộc cùng một mô hình ánh xạ trên mọi nền tảng.** Linux hiện đại thường dùng một-một, nhưng API POSIX không quy định chi tiết đó.
- **Concurrency và parallelism khác nhau.** Luân phiên tác vụ tạo concurrency; thực thi đồng thời trên nhiều lõi mới là parallelism.
- **Tạo thêm luồng không luôn làm chương trình nhanh hơn.** Chi phí lập lịch, đồng bộ và tranh chấp tài nguyên có thể lớn hơn lợi ích.

## 12. Tự kiểm tra

1. ULT được quản lý ở tầng nào và kernel nhìn thấy điều gì khi nhiều ULT dùng chung một KLT?
2. Vì sao một thao tác system call chặn có thể làm đình trệ toàn bộ ULT trong mô hình nhiều-một?
3. Mô hình một-một hỗ trợ chạy song song như thế nào và phải trả thêm chi phí gì?
4. Mô hình nhiều-nhiều kết hợp vai trò của runtime và kernel ra sao?
5. Mô hình hai tầng khác nhiều-nhiều ở khả năng nào?
6. Vì sao số lượng goroutine hoặc virtual thread có thể lớn hơn số lượng luồng hệ điều hành?
7. Hãy phân biệt concurrency và parallelism bằng ví dụ máy đơn lõi và máy đa lõi.
8. Vì sao các luồng cùng tiến trình vẫn cần mutex hoặc cơ chế đồng bộ khi cập nhật dữ liệu dùng chung?

Khi trả lời được các câu hỏi này, người học có thể mô tả vai trò của ULT và KLT, giải thích bốn mô hình ánh xạ, dự đoán ảnh hưởng của thao tác chặn và đánh giá sự đánh đổi giữa chi phí quản lý, khả năng song song và mức kiểm soát của runtime.
