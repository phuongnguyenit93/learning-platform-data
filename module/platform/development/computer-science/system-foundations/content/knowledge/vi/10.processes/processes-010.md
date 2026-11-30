# Tín hiệu, kết thúc mềm, kết thúc cưỡng bức và thu dọn tài nguyên

Trong mô-đun **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học xây dựng kiến thức nền tảng về hệ thống máy tính từ biểu diễn nhị phân, logic số, CPU, bộ nhớ và biên dịch đến tiến trình, luồng và hệ điều hành. Người học kết nối cơ chế lưu trữ, mạng, ảo hóa, container và hệ phân tán để giải thích hiệu năng, đồng bộ và độ tin cậy. Trong chương **Tiến trình**, bài này giải thích cách một tiến trình nhận yêu cầu dừng, kết thúc có kiểm soát, bị buộc dừng và giải phóng tài nguyên.

Một tiến trình thường quản lý nhiều loại tài nguyên cùng lúc: bộ nhớ, tệp, socket mạng, kết nối cơ sở dữ liệu, luồng công việc và tiến trình con. Khi tiến trình kết thúc, hệ điều hành có thể thu hồi nhiều tài nguyên ở cấp hệ thống, nhưng chỉ ứng dụng mới biết cách hoàn tất công việc đang dang dở và giữ dữ liệu ở trạng thái nhất quán. Vì vậy, cách dừng tiến trình ảnh hưởng trực tiếp đến độ tin cậy của chương trình.

## 1. Tín hiệu là thông báo điều khiển tiến trình

**Tín hiệu (signal)** là một thông báo mà hệ điều hành hoặc một tiến trình khác gửi đến tiến trình đích để báo rằng một sự kiện cần được xử lý. Tín hiệu thường dùng để yêu cầu tiến trình dừng, thông báo người dùng đã nhấn Ctrl+C, báo lỗi khi thực thi hoặc thông báo trạng thái của tiến trình con.

Trên các hệ điều hành kiểu Unix, tín hiệu có thể phát sinh từ nhiều nguồn:

- Người dùng nhấn tổ hợp phím như Ctrl+C trong terminal.
- Một tiến trình khác gửi tín hiệu bằng lời gọi hệ thống hoặc lệnh như **kill**.
- Hệ điều hành phát hiện tình huống đặc biệt, chẳng hạn tiến trình truy cập vùng nhớ không hợp lệ.
- Trình quản lý dịch vụ hoặc bộ giám sát yêu cầu một tiến trình dừng.

Tín hiệu là cơ chế thông báo và điều khiển, không phải kênh truyền dữ liệu tùy ý. Chương trình không nên dùng tín hiệu thông thường để gửi một lượng lớn thông tin. Trên POSIX, các tín hiệu thông thường đang chờ có thể được gộp lại: nếu cùng một tín hiệu xuất hiện nhiều lần trước khi tiến trình xử lý nó, chương trình có thể chỉ nhận biết một lần. Tín hiệu thời gian thực có quy tắc xếp hàng riêng.

### Cách tiến trình phản ứng với tín hiệu

Khi một tín hiệu được gửi đến, tiến trình có thể phản ứng theo một trong các cách sau:

1. **Hành động mặc định:** hệ điều hành áp dụng hành động được định nghĩa cho tín hiệu đó, chẳng hạn kết thúc tiến trình, tạm dừng hoặc bỏ qua tín hiệu.
2. **Bỏ qua:** tiến trình yêu cầu hệ điều hành không thực hiện hành động đối với tín hiệu đó, nếu loại tín hiệu cho phép.
3. **Bắt và xử lý:** chương trình đăng ký một hàm xử lý tín hiệu (signal handler) để nhận biết và phản ứng với sự kiện.

Một số tín hiệu đặc biệt không thể bị bắt, bỏ qua hoặc chặn. Trên POSIX, **SIGKILL** và **SIGSTOP** thuộc nhóm này. SIGKILL yêu cầu kết thúc tiến trình; SIGSTOP yêu cầu tạm dừng tiến trình. SIGSTOP không kết thúc tiến trình và SIGCONT có thể yêu cầu tiến trình tiếp tục chạy.

Một số tín hiệu POSIX thường gặp:

| Tín hiệu | Ý nghĩa thường gặp | Hành động mặc định hoặc lưu ý |
|---|---|---|
| SIGINT | Người dùng yêu cầu ngắt, thường qua Ctrl+C | Kết thúc tiến trình nếu không được xử lý |
| SIGTERM | Yêu cầu tiến trình kết thúc | Kết thúc tiến trình nếu chương trình không xử lý tín hiệu |
| SIGKILL | Buộc tiến trình kết thúc ngay | Không thể bắt, bỏ qua hoặc chặn |
| SIGSTOP | Tạm dừng tiến trình | Không thể bắt, bỏ qua hoặc chặn |
| SIGCONT | Tiếp tục tiến trình đang bị tạm dừng | Cho phép tiến trình chạy tiếp |
| SIGHUP | Terminal hoặc phiên điều khiển bị ngắt | Hành động mặc định thường là kết thúc; một số dịch vụ dùng tín hiệu này cho mục đích riêng |
| SIGCHLD | Tiến trình con thay đổi trạng thái | Thường dùng để cha biết cần kiểm tra hoặc thu nhận trạng thái của con |

Tên và một số chi tiết tín hiệu phụ thuộc hệ điều hành. Bảng trên mô tả quy ước phổ biến của POSIX; chương trình đa nền tảng cần dùng cơ chế điều khiển tiến trình phù hợp với từng hệ điều hành.

### Lệnh kill không đồng nghĩa với kết thúc cưỡng bức

Trên Unix/Linux, lệnh **kill** gửi một tín hiệu đến tiến trình. Nếu không chỉ định tín hiệu, lệnh thường gửi SIGTERM. Vì vậy, tên lệnh không có nghĩa là tiến trình chắc chắn bị chấm dứt ngay lập tức.

Ví dụ, yêu cầu tiến trình có PID 4242 dừng theo cách thông thường:

~~~sh
kill -TERM 4242
~~~

Lệnh trên gửi SIGTERM. Tiến trình có thể bắt tín hiệu để thực hiện quy trình đóng an toàn. Nếu chương trình không đăng ký xử lý SIGTERM, hành động mặc định thường là kết thúc tiến trình.

## 2. Kết thúc mềm: cho tiến trình thời gian hoàn tất công việc

**Kết thúc mềm (graceful shutdown)** là quy trình dừng trong đó ứng dụng nhận yêu cầu kết thúc và chủ động hoàn tất những bước cần thiết trước khi thoát. Mục tiêu là hạn chế mất dữ liệu, tránh để công việc ở trạng thái dở dang và đóng các kết nối theo đúng giao thức.

Trong môi trường POSIX, SIGTERM thường được dùng để yêu cầu kết thúc mềm. Tuy nhiên, bản thân SIGTERM chỉ là tín hiệu yêu cầu. Việc dừng có trật tự phụ thuộc vào cách ứng dụng xử lý tín hiệu và thiết kế quy trình đóng của nó.

Một tiến trình dịch vụ có thể thực hiện các bước sau:

1. **Ghi nhận yêu cầu dừng:** đánh dấu trạng thái shutdown đã được yêu cầu.
2. **Ngừng nhận công việc mới:** đóng cổng tiếp nhận, ngừng lấy việc khỏi hàng đợi hoặc báo cho bộ cân bằng tải rằng tiến trình sắp ngừng phục vụ.
3. **Xử lý công việc đang chạy:** hoàn tất các yêu cầu còn lại hoặc hủy chúng theo chính sách đã định. Bước này cần giới hạn thời gian để tiến trình không chờ vô hạn.
4. **Lưu trạng thái cần thiết:** ghi checkpoint, lưu dữ liệu, hoàn tất hoặc rollback giao dịch theo quy tắc nghiệp vụ.
5. **Đóng tài nguyên:** đóng tệp và socket, giải phóng khóa, kết thúc luồng và thông báo cho tiến trình con nếu cần.
6. **Thoát:** trả về mã thoát phù hợp để tiến trình cha hoặc bộ giám sát biết kết quả.

Ví dụ, khi một dịch vụ web nhận SIGTERM, nó có thể ngừng nhận yêu cầu HTTP mới, tiếp tục xử lý các yêu cầu đang thực hiện trong một khoảng thời gian, ghi log cuối phiên, đóng kết nối cơ sở dữ liệu rồi thoát. Nhờ vậy, người dùng ít gặp lỗi giữa chừng hơn và dịch vụ có cơ hội lưu trạng thái nhất quán.

### Xử lý tín hiệu an toàn trong chương trình

Hàm xử lý tín hiệu có thể được gọi vào thời điểm chương trình không dự đoán trước. Vì vậy, hàm này nên làm rất ít việc. Với chương trình C trên POSIX, một cách phổ biến là chỉ đặt một cờ để vòng lặp chính nhận biết yêu cầu dừng; phần thu dọn thực sự diễn ra trong luồng thực thi bình thường.

~~~c
#include <signal.h>
#include <stdlib.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_sigterm(int signal_number) {
    (void)signal_number;
    stop_requested = 1;
}

int main(void) {
    struct sigaction action = {0};
    sigset_t term_set;
    sigset_t original_mask;
    sigset_t wait_mask;

    action.sa_handler = handle_sigterm;
    sigemptyset(&action.sa_mask);

    if (sigaction(SIGTERM, &action, NULL) == -1) {
        return EXIT_FAILURE;
    }

    sigemptyset(&term_set);
    sigaddset(&term_set, SIGTERM);
    if (sigprocmask(SIG_BLOCK, &term_set, &original_mask) == -1) {
        return EXIT_FAILURE;
    }

    wait_mask = original_mask;
    sigdelset(&wait_mask, SIGTERM);

    while (!stop_requested) {
        sigsuspend(&wait_mask);
    }

    if (sigprocmask(SIG_SETMASK, &original_mask, NULL) == -1) {
        return EXIT_FAILURE;
    }

    /*
     * Thực hiện trong luồng chính:
     * 1. Ngừng nhận công việc mới.
     * 2. Hoàn tất hoặc hủy công việc đang chạy.
     * 3. Lưu trạng thái và đóng tài nguyên.
     */
    return EXIT_SUCCESS;
}
~~~

Trong ví dụ, **volatile sig_atomic_t** là kiểu cờ phù hợp cho việc chia sẻ giá trị đơn giản giữa hàm xử lý tín hiệu và luồng thực thi chính theo quy tắc POSIX/C. Ví dụ giả định chương trình đơn luồng: chương trình chặn SIGTERM trước khi kiểm tra cờ rồi dùng **sigsuspend** để tạm thời thay mặt nạ trong lúc chờ. Việc chờ và mở tín hiệu diễn ra nguyên tử, tránh bỏ lỡ tín hiệu ở khoảng giữa kiểm tra cờ và đi ngủ. Trong chương trình nhiều luồng, việc chọn luồng nhận tín hiệu và quản lý mặt nạ cần được thiết kế riêng; POSIX cung cấp **pthread_sigmask** để điều chỉnh mặt nạ theo luồng. Hàm xử lý chỉ cập nhật cờ. Không nên gọi các hàm có thể không an toàn trong ngữ cảnh xử lý tín hiệu như thao tác cấp phát bộ nhớ, ghi log bằng thư viện I/O thông thường hoặc khóa mutex bên trong signal handler. Những thao tác đó có thể gây deadlock hoặc làm hỏng trạng thái nội bộ của thư viện.

Chương trình nhiều luồng cần thiết kế việc nhận và phân phối yêu cầu dừng một cách nhất quán. Chẳng hạn, luồng điều phối có thể nhận yêu cầu rồi thông báo cho các luồng công việc qua hàng đợi hoặc cơ chế đồng bộ của chương trình.

Kết thúc mềm cũng cần **thời hạn (deadline)**. Nếu ứng dụng chờ một yêu cầu mạng không bao giờ hoàn tất hoặc bị kẹt khi đóng tài nguyên, tiến trình có thể không thoát. Bộ giám sát thường cho tiến trình một khoảng thời gian để dừng; hết thời hạn, nó có thể chuyển sang kết thúc cưỡng bức.

## 3. Kết thúc cưỡng bức: hệ điều hành chấm dứt tiến trình

**Kết thúc cưỡng bức (forced termination)** xảy ra khi tiến trình bị chấm dứt mà ứng dụng không có cơ hội chạy quy trình thu dọn thông thường. Cách này được dùng khi tiến trình bị treo, không phản hồi, vượt quá thời hạn dừng hoặc cần bị loại bỏ ngay để bảo vệ hệ thống.

Trên POSIX, SIGKILL là tín hiệu kết thúc cưỡng bức. Chương trình không thể bắt, bỏ qua hoặc chặn SIGKILL, nên không thể dùng signal handler để lưu dữ liệu hay đóng kết nối trước khi bị chấm dứt.

~~~sh
kill -KILL 4242
~~~

Lệnh trên yêu cầu hệ điều hành chấm dứt tiến trình có PID 4242. Chỉ nên dùng sau khi tiến trình không dừng theo chính sách kết thúc mềm hoặc khi có lý do vận hành cần chấm dứt ngay.

Trên Windows, các cơ chế tương đương về mục đích gồm thao tác kết thúc tiến trình từ công cụ quản trị hoặc API như **TerminateProcess**. Windows cũng có cơ chế điều khiển dịch vụ và sự kiện điều khiển console để ứng dụng nhận yêu cầu dừng có trật tự. Tên tín hiệu POSIX không áp dụng nguyên trạng cho Windows.

### Hệ điều hành vẫn thu hồi tài nguyên của tiến trình

Khi tiến trình bị chấm dứt, hệ điều hành vẫn phải thu hồi các tài nguyên mà nó quản lý trực tiếp, chẳng hạn không gian địa chỉ ảo, trạng thái lập lịch và các mô tả tệp hoặc handle thuộc tiến trình. Điều này ngăn một tiến trình đã chết tiếp tục chiếm toàn bộ tài nguyên hệ thống của nó.

Tuy nhiên, thu hồi tài nguyên cấp hệ điều hành không đồng nghĩa với việc mọi công việc của ứng dụng đã được hoàn tất. Hệ điều hành không thể tự suy luận rằng một giao dịch nghiệp vụ cần được rollback, một tệp tạm cần xóa hay một máy chủ từ xa cần nhận thông báo kết thúc phiên.

### So sánh hai cách kết thúc

| Khía cạnh | Kết thúc mềm | Kết thúc cưỡng bức |
|---|---|---|
| Cách bắt đầu | Gửi yêu cầu dừng, thường là SIGTERM trên POSIX | Buộc hệ điều hành chấm dứt, thường là SIGKILL trên POSIX |
| Quyền chủ động của ứng dụng | Có thể xử lý yêu cầu và chạy quy trình đóng | Không có cơ hội chạy quy trình thu dọn thông thường |
| Công việc đang chạy | Có thể hoàn tất hoặc hủy theo chính sách | Có thể bị ngắt giữa chừng |
| Dữ liệu trong bộ đệm của ứng dụng | Có cơ hội ghi ra nơi lưu trữ | Có thể mất nếu chưa được ghi |
| Tài nguyên do hệ điều hành quản lý | Được thu hồi khi tiến trình thoát | Được thu hồi khi tiến trình bị chấm dứt |
| Trạng thái bên ngoài tiến trình | Có thể được đóng hoặc cập nhật có trật tự | Có thể còn dở dang và cần cơ chế phục hồi |

## 4. Thu dọn tài nguyên ở những lớp khác nhau

Để hiểu đúng tác động của việc kết thúc tiến trình, cần phân biệt tài nguyên do hệ điều hành quản lý với trạng thái do ứng dụng hoặc hệ thống bên ngoài quản lý.

| Tài nguyên hoặc trạng thái | Khi kết thúc mềm | Khi kết thúc cưỡng bức |
|---|---|---|
| Bộ nhớ heap, stack và không gian địa chỉ của tiến trình | Ứng dụng có thể giải phóng sớm; hệ điều hành thu hồi phần còn lại khi tiến trình thoát | Hệ điều hành thu hồi không gian địa chỉ khi chấm dứt |
| File descriptor, handle và socket | Ứng dụng có thể đóng có trật tự, gửi thông điệp kết thúc giao thức và kiểm tra lỗi | Hệ điều hành đóng các tham chiếu thuộc tiến trình; ứng dụng không kịp gửi thông điệp kết thúc ở cấp giao thức |
| Bộ đệm I/O trong thư viện | Có thể được flush khi chương trình thoát bình thường | Bộ đệm chỉ tồn tại trong bộ nhớ tiến trình có thể mất |
| Dữ liệu đã ghi vào tệp | Ứng dụng có thể đồng bộ dữ liệu xuống thiết bị lưu trữ khi cần độ bền | Dữ liệu đã được chuyển cho hệ điều hành có thể còn trong cache; độ bền vẫn phụ thuộc cơ chế ghi và đồng bộ |
| Tệp tạm và dữ liệu ứng dụng tạo ra | Có thể xóa hoặc hoàn tất việc đổi tên, cập nhật | Có thể còn lại trên đĩa và cần tác vụ phục hồi hoặc dọn dẹp |
| Giao dịch cơ sở dữ liệu | Có thể commit hoặc rollback rõ ràng trước khi đóng kết nối | Cơ sở dữ liệu có thể rollback giao dịch chưa commit khi phát hiện kết nối mất, nhưng tác động đã commit hoặc tác động bên ngoài có thể vẫn tồn tại |
| Tiến trình con | Ứng dụng có thể yêu cầu con dừng và chờ kết quả | Không thể giả định mọi tiến trình con tự động kết thúc cùng tiến trình cha; việc quản lý phụ thuộc hệ điều hành và bộ giám sát |
| Khóa, lease và tài nguyên từ xa | Có thể giải phóng hoặc thông báo cho dịch vụ sở hữu | Có thể chỉ được giải phóng khi kết nối đóng, lease hết hạn hoặc bộ giám sát phát hiện tiến trình mất |

Một vài điểm cần chú ý:

- **Đóng tệp không luôn đồng nghĩa dữ liệu đã bền vững trên thiết bị.** Thư viện có thể giữ dữ liệu trong bộ đệm của tiến trình; hệ điều hành cũng có thể dùng cache. Ứng dụng cần dùng cơ chế đồng bộ phù hợp, chẳng hạn **fsync** trên POSIX khi yêu cầu độ bền của dữ liệu.
- **Đóng socket không thay thế giao thức kết thúc phiên.** Ứng dụng có thể cần gửi thông điệp kết thúc, xác nhận hoặc giải phóng tài nguyên ở máy chủ đối tác. Nếu bị buộc dừng, đối tác có thể chỉ phát hiện sự cố qua lỗi kết nối hoặc timeout.
- **Tiến trình con có vòng đời riêng.** Trên Unix, khi tiến trình cha kết thúc, tiến trình con có thể được nhận nuôi bởi một tiến trình quản lý khác. Nếu ứng dụng cần dừng toàn bộ nhóm công việc, nó phải phối hợp với cơ chế quản lý tiến trình hoặc bộ giám sát phù hợp.
- **Khóa và giao dịch có quy tắc riêng.** Một số khóa cấp hệ điều hành được giải phóng khi tiến trình đóng tài nguyên hoặc thoát; trạng thái đồng bộ ở cấp ứng dụng vẫn có thể cần khôi phục. Cơ sở dữ liệu thường có khả năng rollback giao dịch chưa commit, nhưng không thể hoàn tác mọi tác động đã xảy ra ở hệ thống bên ngoài.

Vì vậy, một hệ thống tin cậy thường kết hợp quy trình kết thúc mềm với cơ chế phục hồi khi tiến trình bị dừng bất ngờ. Ví dụ, cơ sở dữ liệu dùng log giao dịch để khôi phục sau sự cố; ứng dụng xử lý tác vụ dùng mã tác vụ và thao tác idempotent để có thể thử lại mà không tạo tác động trùng lặp.

## 5. Vai trò của tiến trình cha và việc thu nhận trạng thái kết thúc

Khi một tiến trình con kết thúc, tiến trình cha thường cần biết kết quả để ghi nhận thành công, xử lý lỗi hoặc khởi động lại công việc. Trên POSIX, tiến trình cha dùng **wait** hoặc **waitpid** để thu nhận trạng thái kết thúc của tiến trình con.

Nếu tiến trình con đã kết thúc nhưng cha chưa thu nhận trạng thái, hệ thống Unix có thể giữ lại một bản ghi tiến trình tối thiểu gọi là **zombie**. Zombie không còn thực thi và không giữ không gian địa chỉ của tiến trình như một tiến trình đang chạy; nó tồn tại để cha có thể đọc mã thoát hoặc thông tin kết thúc. Khi cha gọi wait/waitpid, bản ghi này được giải phóng.

Một tiến trình con mất cha được gọi là tiến trình mồ côi (orphan). Hệ điều hành sẽ chuyển nó cho một tiến trình quản lý thích hợp để tiếp tục quản lý vòng đời. Điều này không có nghĩa tiến trình mồ côi tự động bị kết thúc.

Cần phân biệt ba sự kiện:

1. **Tiến trình đã dừng chạy:** CPU không còn lập lịch cho tiến trình đó.
2. **Hệ điều hành đã thu hồi tài nguyên của tiến trình:** bộ nhớ và tài nguyên gắn với tiến trình được giải phóng theo quy tắc hệ điều hành.
3. **Tiến trình cha đã thu nhận trạng thái kết thúc:** thông tin kết thúc được lấy ra và bản ghi chờ được giải phóng.

Ba sự kiện này liên quan nhưng không nhất thiết xảy ra cùng một thời điểm.

## 6. Luồng kết thúc trong một hệ thống thực tế

Một bộ quản lý dịch vụ thường phối hợp kết thúc mềm và kết thúc cưỡng bức theo thời hạn. Sơ đồ sau mô tả một tiến trình POSIX nhận yêu cầu dừng:

~~~mermaid
flowchart TD
    A["Bộ giám sát gửi SIGTERM"] --> B["Tiến trình ghi nhận yêu cầu dừng"]
    B --> C["Ngừng nhận công việc mới"]
    C --> D["Hoàn tất hoặc hủy công việc đang chạy"]
    D --> E["Lưu trạng thái và đóng tài nguyên"]
    E --> F["Tiến trình thoát"]
    F --> G["Hệ điều hành thu hồi tài nguyên"]
    G --> H["Tiến trình cha thu nhận trạng thái"]
    B --> I{"Đã hết thời hạn dừng?"}
    C --> I
    D --> I
    E --> I
    I -->|Có| J["Bộ giám sát gửi SIGKILL"]
    J --> K["Hệ điều hành chấm dứt tiến trình"]
    K --> G
    I -->|Chưa| D
~~~

Ví dụ, khi triển khai phiên bản mới của một dịch vụ:

1. Bộ điều phối ngừng chuyển yêu cầu mới đến bản dịch vụ cũ.
2. Bộ giám sát gửi SIGTERM để yêu cầu tiến trình dừng.
3. Dịch vụ ngừng nhận kết nối mới, xử lý các yêu cầu còn lại trong thời hạn cho phép, lưu trạng thái cần thiết và đóng kết nối.
4. Nếu tiến trình thoát đúng hạn, bộ giám sát ghi nhận kết quả và tiếp tục triển khai.
5. Nếu tiến trình bị treo hoặc vượt thời hạn, bộ giám sát gửi tín hiệu cưỡng bức. Sau đó, hệ thống có thể cần kiểm tra giao dịch dở dang, tác vụ chưa hoàn tất hoặc tệp tạm khi khởi động lại.

Trong container, lệnh dừng của runtime thường gửi tín hiệu dừng đã cấu hình (thường là SIGTERM trên Linux), chờ trong một khoảng thời gian rồi mới gửi SIGKILL nếu tiến trình vẫn còn chạy. Vì vậy, ứng dụng chạy trong container vẫn cần xử lý tín hiệu và có thời hạn đóng dịch vụ phù hợp. Nếu container chạy nhiều tiến trình, cần có tiến trình quản lý hoặc init phù hợp để chuyển tiếp tín hiệu và thu nhận trạng thái của tiến trình con.

## 7. Nguyên tắc thiết kế quy trình dừng đáng tin cậy

Một ứng dụng có thể giảm rủi ro khi kết thúc bằng các nguyên tắc sau:

- **Dừng nhận việc trước khi đóng tài nguyên:** tránh tạo thêm công việc mới trong lúc đang thu dọn.
- **Giới hạn thời gian chờ:** mỗi bước chờ công việc, kết nối hoặc tiến trình con cần có timeout phù hợp.
- **Làm cho thao tác thu dọn có thể lặp lại:** nếu một phần quy trình đóng đã chạy trước khi xảy ra lỗi, lần phục hồi tiếp theo không nên làm hỏng trạng thái.
- **Lưu trạng thái theo cách có thể phục hồi:** dùng checkpoint, log giao dịch hoặc hàng đợi bền vững thay vì chỉ dựa vào bộ nhớ tiến trình.
- **Không phụ thuộc hoàn toàn vào signal handler:** handler nên ngắn; quy trình đóng chính cần chạy trong ngữ cảnh thực thi bình thường.
- **Quản lý tiến trình con rõ ràng:** gửi yêu cầu dừng, chờ trạng thái và xử lý trường hợp tiến trình con không phản hồi.
- **Chuẩn bị cho việc bị dừng đột ngột:** khi khởi động, kiểm tra và phục hồi các giao dịch, tệp tạm hoặc tác vụ có thể còn dang dở.
- **Ghi nhận nguyên nhân và kết quả:** log yêu cầu dừng, thời gian chờ, bước thu dọn và mã thoát để hỗ trợ chẩn đoán.

Kết thúc mềm giúp ứng dụng tự bảo vệ tính nhất quán của dữ liệu và tài nguyên. Kết thúc cưỡng bức giúp hệ thống xử lý tiến trình không còn đáp ứng. Một hệ điều hành có thể thu hồi tài nguyên thuộc quyền quản lý của nó trong cả hai trường hợp, nhưng độ tin cậy của toàn hệ thống còn phụ thuộc vào cách ứng dụng lưu trạng thái, đóng giao tiếp và phục hồi công việc sau khi tiến trình kết thúc.
