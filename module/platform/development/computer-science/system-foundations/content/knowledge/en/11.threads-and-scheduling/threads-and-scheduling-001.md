# Luồng là gì: ngăn xếp riêng và không gian địa chỉ dùng chung

Một **luồng (thread)** là một dòng thực thi bên trong một **tiến trình (process)**. Một tiến trình có thể chỉ có một luồng hoặc có nhiều luồng cùng thực hiện công việc. Các luồng trong cùng tiến trình dùng chung không gian địa chỉ ảo và nhiều tài nguyên của tiến trình, nhưng mỗi luồng có ngữ cảnh CPU và ngăn xếp riêng.

Hai đặc điểm này giải thích vì sao các luồng có thể trao đổi dữ liệu nhanh qua bộ nhớ, đồng thời cũng giải thích vì sao chương trình đa luồng cần cơ chế đồng bộ. Để hiểu cách hệ điều hành lập lịch, quản lý bộ nhớ và xử lý tranh chấp, trước hết cần phân biệt phần trạng thái thuộc về từng luồng với phần tài nguyên được cả tiến trình chia sẻ.

## 1. Phân biệt tiến trình và luồng

Tiến trình là môi trường thực thi mà hệ điều hành quản lý. Nó có không gian địa chỉ ảo, mã chương trình, dữ liệu, vùng nhớ cấp phát động và các tài nguyên như tệp đang mở. Luồng là một đường thực thi trong môi trường đó: nó có thể chạy các lệnh của chương trình, gọi hàm, tạm dừng và tiếp tục độc lập với các luồng khác.

| Khía cạnh | Tiến trình | Luồng |
| --- | --- | --- |
| Vai trò | Môi trường thực thi và sở hữu tài nguyên | Đơn vị thực thi bên trong tiến trình |
| Không gian địa chỉ | Có không gian địa chỉ ảo riêng | Dùng chung không gian địa chỉ của tiến trình |
| Ngữ cảnh CPU | Chứa một hoặc nhiều luồng thực thi | Có bộ đếm chương trình và tập thanh ghi riêng khi được hệ điều hành quản lý như một luồng |
| Ngăn xếp | Mỗi luồng trong tiến trình có ngăn xếp riêng | Có ngăn xếp riêng để lưu trạng thái lời gọi hàm |
| Trao đổi dữ liệu | Thường cần cơ chế giao tiếp giữa tiến trình | Có thể đọc và ghi trực tiếp vùng nhớ chung |

Hai tiến trình thông thường bị cô lập bởi không gian địa chỉ riêng. Một tiến trình không thể tùy ý đọc vùng nhớ của tiến trình khác; muốn trao đổi dữ liệu, chúng cần cơ chế như pipe, socket hoặc vùng nhớ chia sẻ được thiết lập rõ ràng.

Các luồng trong cùng tiến trình có thể truy cập những vùng nhớ chung mà tiến trình sở hữu. Vì vậy, chúng thường trao đổi dữ liệu thuận tiện hơn và tránh được một số chi phí giao tiếp giữa tiến trình. Đổi lại, một luồng ghi dữ liệu trong khi luồng khác đang đọc hoặc ghi cùng dữ liệu có thể tạo ra lỗi đồng bộ.

## 2. Trạng thái riêng của mỗi luồng

Để có thể tạm dừng rồi tiếp tục đúng vị trí, mỗi luồng cần một **ngữ cảnh thực thi** riêng. Với luồng do hệ điều hành lập lịch, ngữ cảnh này thường bao gồm:

- **Bộ đếm chương trình (program counter):** xác định lệnh tiếp theo cần thực hiện.
- **Các thanh ghi CPU:** lưu toán hạng, kết quả trung gian, con trỏ và trạng thái xử lý của luồng.
- **Con trỏ ngăn xếp (stack pointer):** trỏ đến vị trí hiện tại trong ngăn xếp của luồng.
- **Ngăn xếp riêng:** lưu thông tin phục vụ các lời gọi hàm và những biến tự động cần có vùng lưu trữ.
- **Trạng thái và thông tin quản lý luồng:** chẳng hạn trạng thái sẵn sàng, đang chạy hoặc chờ; cách biểu diễn cụ thể tùy hệ điều hành.

Khi một luồng gọi hàm, chương trình cần lưu thông tin để có thể quay lại nơi gọi sau khi hàm kết thúc. Thông tin đó cùng các dữ liệu phục vụ lời gọi thường được tổ chức thành **khung ngăn xếp (stack frame)**. Một khung có thể chứa địa chỉ quay về, tham số, biến cục bộ và dữ liệu tạm. Trình biên dịch có thể giữ một số biến trong thanh ghi, loại bỏ biến không cần thiết hoặc tối ưu khung ngăn xếp; do đó không nên hiểu rằng mọi biến cục bộ trong mã nguồn luôn tương ứng với một ô nhớ trên stack.

Mỗi luồng có ngăn xếp riêng để các lời gọi hàm của luồng này không ghi đè khung ngăn xếp của luồng kia. Ví dụ, nếu hai luồng cùng chạy hàm `calculate`, mỗi lần gọi hàm có các biến tự động và trạng thái lời gọi riêng.

Ngăn xếp của các luồng thường là những vùng địa chỉ ảo riêng biệt nằm trong cùng không gian địa chỉ của tiến trình. Hướng tăng hoặc giảm địa chỉ của stack phụ thuộc kiến trúc và quy ước hệ thống; chương trình không nên dựa vào một hướng cố định.

## 3. Không gian địa chỉ dùng chung

Không gian địa chỉ ảo mô tả các địa chỉ mà mã chương trình có thể sử dụng. Hệ điều hành và phần cứng bộ nhớ ánh xạ các vùng địa chỉ này tới bộ nhớ vật lý hoặc tới nội dung được nạp từ tệp khi cần.

Trong cùng một tiến trình, các luồng thường cùng nhìn thấy những vùng như:

- **Mã chương trình và thư viện được ánh xạ:** các luồng có thể thực thi cùng mã lệnh.
- **Dữ liệu toàn cục và biến `static`:** một vị trí lưu trữ được nhiều luồng truy cập.
- **Heap:** vùng cấp phát động, thường được dùng để tạo đối tượng có thể được nhiều luồng tham chiếu.
- **Các vùng nhớ ánh xạ:** ví dụ tệp được ánh xạ vào bộ nhớ hoặc vùng nhớ chia sẻ mà tiến trình đã thiết lập.

Mỗi luồng vẫn sử dụng ngăn xếp riêng và có trạng thái thanh ghi riêng. Ngoài ra, một số hệ thống cung cấp **lưu trữ cục bộ theo luồng (thread-local storage)**: biến có tên dùng chung trong mã nguồn nhưng mỗi luồng có một bản lưu trữ độc lập.

Sơ đồ dưới đây minh họa quan hệ khái niệm. Các vùng được vẽ cạnh nhau để dễ phân biệt, không thể hiện kích thước, thứ tự địa chỉ hay cách bố trí cụ thể của một hệ điều hành.

```mermaid
flowchart TB
    P[Tiến trình P<br/>Một không gian địa chỉ ảo]
    P --> CODE[Mã chương trình và thư viện<br/>Dùng chung]
    P --> GLOBAL[Dữ liệu toàn cục và static<br/>Dùng chung]
    P --> HEAP[Heap và vùng nhớ ánh xạ<br/>Dùng chung]
    P --> TA[Luồng A]
    P --> TB[Luồng B]
    TA --> CA[PC và thanh ghi A<br/>Riêng]
    TA --> SA[Ngăn xếp A<br/>Riêng]
    TB --> CB[PC và thanh ghi B<br/>Riêng]
    TB --> SB[Ngăn xếp B<br/>Riêng]
```

Điểm cần nhớ là **dùng chung không gian địa chỉ không có nghĩa là dùng chung mọi trạng thái**. Hai luồng có thể cùng đọc một biến toàn cục, nhưng mỗi luồng vẫn có vị trí thực thi và ngăn xếp riêng để theo dõi lời gọi hàm của chính nó.

## 4. Ví dụ: hai luồng, hai ngăn xếp và một biến chung

Ví dụ C dưới đây tạo hai luồng POSIX. Mỗi luồng tăng biến `local_count` của riêng nó và cùng tăng biến toàn cục `shared_counter`.

```c
#include <pthread.h>
#include <stdio.h>

#define ITERATIONS 100000

static long shared_counter = 0;
static pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;

struct worker_arg {
    int id;
};

static void *worker(void *opaque) {
    struct worker_arg *arg = opaque;
    int local_count = 0;

    for (int i = 0; i < ITERATIONS; ++i) {
        ++local_count;

        pthread_mutex_lock(&counter_mutex);
        ++shared_counter;
        pthread_mutex_unlock(&counter_mutex);
    }

    printf("Luồng %d: local_count = %d\n", arg->id, local_count);
    return NULL;
}

int main(void) {
    pthread_t threads[2];
    struct worker_arg args[2] = {{.id = 1}, {.id = 2}};
    int created = 0;

    for (int i = 0; i < 2; ++i) {
        if (pthread_create(&threads[i], NULL, worker, &args[i]) != 0) {
            fprintf(stderr, "Khong tao duoc luong %d\n", i + 1);
            break;
        }
        ++created;
    }

    for (int i = 0; i < created; ++i) {
        pthread_join(threads[i], NULL);
    }

    if (created != 2) {
        return 1;
    }

    printf("shared_counter = %ld\n", shared_counter);
    return 0;
}
```

Có thể biên dịch trên hệ thống hỗ trợ POSIX Threads bằng lệnh:

```bash
cc -std=c11 -Wall -Wextra -pthread threads.c -o threads
./threads
```

Kết quả có thể in hai dòng `local_count` theo thứ tự khác nhau vì lịch chạy không cố định. Mỗi dòng sẽ có giá trị `100000`; sau khi cả hai luồng kết thúc, `shared_counter` có giá trị `200000`.

Trong ví dụ:

- `local_count` là biến tự động trong hàm `worker`. Mỗi lần gọi `worker` có khung ngăn xếp riêng, nên hai luồng không tăng cùng một biến `local_count`.
- `shared_counter` là biến toàn cục. Cả hai luồng truy cập cùng một vị trí trong không gian địa chỉ của tiến trình.
- `counter_mutex` cũng là trạng thái dùng chung. Mutex bảo đảm mỗi lần chỉ có một luồng thực hiện thao tác tăng biến chung trong vùng được bảo vệ.
- `args` là mảng cục bộ trong `main`. Chương trình truyền địa chỉ từng phần tử cho luồng tương ứng và chỉ kết thúc `main` sau khi đã `pthread_join` các luồng được tạo thành công. Vì vậy, vùng nhớ chứa đối số còn tồn tại trong suốt thời gian luồng sử dụng nó.

Nếu bỏ hai thao tác khóa và mở khóa mutex, hai luồng có thể cùng đọc rồi ghi `shared_counter` mà không có đồng bộ. Trong C, truy cập xung đột như vậy tạo ra **data race** và hành vi của chương trình không được bảo đảm; kết quả có thể khác `200000`. Việc biến nằm trong vùng nhớ dùng chung không tự làm cho thao tác tăng trở thành nguyên tử.

## 5. Dùng chung bộ nhớ cần đồng bộ

Khi nhiều luồng đọc và ghi cùng một dữ liệu, chương trình phải xác định cách phối hợp. Một số cơ chế thường gặp là:

- **Mutex:** bảo vệ một vùng tới hạn để các luồng không đồng thời thực hiện phần cập nhật cần loại trừ lẫn nhau.
- **Biến nguyên tử (atomic):** hỗ trợ những thao tác đọc, ghi hoặc cập nhật có tính nguyên tử theo mô hình bộ nhớ của ngôn ngữ.
- **Condition variable:** cho phép luồng chờ đến khi một điều kiện liên quan đến dữ liệu chung được thỏa mãn.
- **Join hoặc cơ chế hoàn tất tương đương:** giúp một luồng chờ luồng khác kết thúc trước khi sử dụng kết quả hoặc giải phóng dữ liệu mà luồng đó cần.

Chọn cơ chế dựa trên quan hệ giữa các thao tác, không chỉ dựa trên việc một biến có được khai báo là toàn cục hay không. Một biến heap được chia sẻ qua con trỏ cũng cần đồng bộ như biến toàn cục. Ngược lại, một đối tượng được nhiều luồng đọc nhưng không ai thay đổi có thể không cần khóa, nếu vòng đời và cách công bố đối tượng được quản lý đúng.

Từ khóa `volatile` không thay thế mutex hoặc atomic trong lập trình đa luồng C/C++. Nó không tự bảo đảm thao tác nguyên tử và không thiết lập quan hệ đồng bộ giữa các luồng.

## 6. Những hiểu nhầm thường gặp

**“Mỗi luồng có stack riêng nên không thể truy cập dữ liệu của luồng khác.”** Không đúng. Các stack nằm trong cùng không gian địa chỉ tiến trình. Nếu một luồng có con trỏ hợp lệ tới vùng stack của luồng khác, về mặt địa chỉ nó có thể truy cập vùng đó. Tuy nhiên, việc truy cập còn phụ thuộc quyền bảo vệ bộ nhớ và quan trọng hơn là vòng đời của dữ liệu. Stack riêng không phải ranh giới bảo mật giữa các luồng.

**“Biến cục bộ luôn riêng tư.”** Biến tự động trong một lần gọi hàm thường có vùng lưu trữ riêng cho lần gọi đó. Nhưng biến cục bộ khai báo `static` có thời gian lưu trữ suốt chương trình và được các lần gọi hàm chia sẻ. Một biến cục bộ cũng có thể chứa con trỏ trỏ tới đối tượng heap dùng chung.

**“Truyền con trỏ là chuyển dữ liệu sang stack của luồng nhận.”** Không đúng. Truyền con trỏ chỉ chuyển địa chỉ. Đối tượng mà con trỏ trỏ tới vẫn nằm ở vùng nhớ ban đầu. Nhiều luồng có thể cùng giữ con trỏ tới một đối tượng heap, hoặc một luồng có thể nhận con trỏ tới biến trên stack của luồng khác.

**“Có thể trả về địa chỉ biến cục bộ để luồng khác dùng.”** Không an toàn. Khi hàm kết thúc, thời gian sống của biến tự động trong khung ngăn xếp đó kết thúc. Con trỏ còn lại không làm vùng nhớ tiếp tục hợp lệ. Hãy dùng vùng nhớ có vòng đời đủ dài, chẳng hạn đối tượng được cấp phát động hoặc vùng kết quả do bên gọi sở hữu; đồng thời quy định rõ luồng nào chịu trách nhiệm giải phóng.

**“Tạo thêm luồng không tốn nhiều bộ nhớ vì chúng dùng chung địa chỉ.”** Mỗi luồng vẫn cần stack và thông tin quản lý riêng. Nếu tạo nhiều luồng, tổng bộ nhớ dành cho stack có thể đáng kể. Stack quá nhỏ có thể gây tràn stack; stack quá lớn hoặc quá nhiều luồng cũng làm tăng mức tiêu thụ tài nguyên.

## 7. Liên hệ với lập lịch của hệ điều hành

Với mô hình luồng nhân, hệ điều hành có thể đưa từng luồng vào hàng đợi sẵn sàng và chọn luồng để chạy trên CPU. Khi chuyển từ luồng này sang luồng khác, hệ điều hành lưu ngữ cảnh CPU của luồng đang chạy và khôi phục ngữ cảnh của luồng tiếp theo. Nhờ có bộ đếm chương trình, thanh ghi và stack pointer riêng, mỗi luồng có thể tiếp tục từ trạng thái trước đó.

Các luồng trong cùng tiến trình chia sẻ không gian địa chỉ, nên khi chuyển luồng, hệ điều hành thường không cần tạo một không gian địa chỉ tiến trình mới. Tuy vậy, chuyển ngữ cảnh vẫn có chi phí quản lý và có thể ảnh hưởng cache, bộ nhớ và hiệu năng. Ngoài ra, nhiều luồng cùng sẵn sàng chạy chỉ có thể thực sự chạy đồng thời trên nhiều lõi CPU; trên một lõi, chúng luân phiên sử dụng CPU theo quyết định lập lịch.

Một số môi trường chạy còn có luồng người dùng do runtime quản lý và ánh xạ chúng lên một hoặc nhiều luồng hệ điều hành. Cách ánh xạ ảnh hưởng đến việc luồng nào được hệ điều hành trực tiếp lập lịch, nhưng nguyên tắc về dữ liệu dùng chung và đồng bộ vẫn cần được xem xét trong phạm vi các luồng có thể truy cập cùng vùng nhớ.

## Ghi nhớ

- Tiến trình cung cấp môi trường và tài nguyên; luồng là một dòng thực thi bên trong tiến trình.
- Mỗi luồng có ngữ cảnh CPU và ngăn xếp riêng để theo dõi vị trí thực thi, lời gọi hàm và dữ liệu cục bộ.
- Các luồng cùng tiến trình dùng chung không gian địa chỉ, bao gồm mã chương trình, dữ liệu toàn cục, heap và những vùng nhớ được ánh xạ.
- Ngăn xếp riêng không tạo ra sự cô lập bộ nhớ giữa các luồng. Con trỏ có thể cho phép một luồng truy cập dữ liệu do luồng khác sở hữu, miễn là địa chỉ và vòng đời còn hợp lệ.
- Dữ liệu có thể được nhiều luồng thay đổi cần một quy tắc đồng bộ rõ ràng để tránh data race và lỗi thứ tự thực thi.
