# Chạy trực tiếp trên phần cứng và chạy trong hệ điều hành

Một chương trình muốn hoạt động phải có bộ xử lý thực hiện chỉ thị, bộ nhớ chứa mã và dữ liệu, cùng cách tương tác với các tài nguyên cần thiết. Tuy nhiên, **chương trình không nhất thiết phải có hệ điều hành mới chạy được**. Một số phần mềm thực thi trực tiếp trên phần cứng, còn nhiều ứng dụng khác dựa vào hệ điều hành để được cấp tài nguyên và sử dụng thiết bị.

Trong phạm vi tìm hiểu **runtime của chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình, hai mô hình này cho thấy **môi trường thực thi** được tổ chức ra sao và **ai chịu trách nhiệm cung cấp các dịch vụ trong thời gian chạy**. Chúng không quyết định chương trình được viết bằng ngôn ngữ nào, và cũng không đồng nghĩa với việc máy tính có hay không có mã máy.

## 1. Hai cách tổ chức môi trường thực thi

### 1.1. Chạy trực tiếp trên phần cứng (bare-metal)

Trong ngữ cảnh phát triển ứng dụng, **bare-metal** thường chỉ trường hợp phần mềm thực thi trên phần cứng mà **không có một hệ điều hành quản lý các ứng dụng** ở giữa. Phần mềm phải trực tiếp đảm nhiệm, hoặc tích hợp những thành phần đảm nhiệm, các công việc cần thiết như khởi tạo, truy cập thiết bị, xử lý ngắt và quản lý tài nguyên.

~~~text
        PHẦN MỀM CHẠY TRỰC TIẾP
┌──────────────────────────────────┐
│ Chương trình / firmware          │
│ - logic ứng dụng                 │
│ - mã khởi động                   │
│ - xử lý ngắt, điều khiển I/O     │
│ - cơ chế runtime cần thiết       │
├──────────────────────────────────┤
│ Phần cứng                        │
│ CPU, RAM, bộ nhớ lưu mã, timer,  │
│ bộ điều khiển thiết bị, ngoại vi │
└──────────────────────────────────┘

Có thể có bootloader hoặc firmware nền
trước khi chương trình chính bắt đầu.
~~~

Ví dụ điển hình là phần mềm điều khiển vi điều khiển: sau khi thiết bị bật nguồn, mã điều khiển được khởi động và tiếp tục đọc cảm biến, tính toán, thay đổi tín hiệu điều khiển. Nếu cần lập lịch, vùng nhớ động hay giao tiếp phức tạp, chương trình hoặc thư viện đi kèm phải cung cấp những cơ chế tương ứng.

**Bare-metal không có nghĩa là “không có bất kỳ phần mềm trung gian nào”.** Thiết bị vẫn có thể sử dụng mã trong ROM, firmware khởi tạo, thư viện hỗ trợ, bootloader hay lớp điều khiển thiết bị. Điểm phân biệt là **không có hệ điều hành đang đứng ra quản lý việc thực thi của ứng dụng đó**.

### 1.2. Chạy trong hệ điều hành (OS-hosted)

Trong mô hình phổ biến trên máy tính cá nhân, điện thoại và máy chủ, hệ điều hành khởi tạo và quản lý môi trường mà ứng dụng sử dụng. Ứng dụng thông thường chạy trong **không gian người dùng** (*user space*) và yêu cầu hệ điều hành thực hiện những thao tác cần quyền cao hơn, chẳng hạn mở tệp hoặc giao tiếp với thiết bị.

~~~text
           ỨNG DỤNG CHẠY DƯỚI HỆ ĐIỀU HÀNH
┌──────────────────────────────────────────────┐
│ Ứng dụng A       Ứng dụng B       Dịch vụ C   │
│ Thư viện và runtime hỗ trợ của từng ứng dụng │
├──────────────────────────────────────────────┤
│ Giao diện hệ thống: lời gọi hệ thống, API    │
├──────────────────────────────────────────────┤
│ Nhân hệ điều hành (kernel)                    │
│ Quản lý tiến trình, bộ nhớ, thiết bị, quyền, │
│ lập lịch, xử lý ngắt và tài nguyên           │
├──────────────────────────────────────────────┤
│ Phần cứng                                    │
└──────────────────────────────────────────────┘

Firmware/bootloader có thể tham gia giai đoạn khởi động.
~~~

Sơ đồ trên là **mô hình khái niệm**, không phải lời khẳng định rằng mọi hệ điều hành đều có cùng kiến trúc. Chức năng có thể nằm ở nhân, tiến trình dịch vụ, thư viện hoặc các lớp khác. Chẳng hạn, trình điều khiển thiết bị (*driver*) có thể vận hành trong nhân hoặc trong không gian người dùng tùy thiết kế hệ điều hành.

Lưu ý một điểm quan trọng: **CPU vẫn trực tiếp thực hiện các chỉ thị máy của chương trình**. Hệ điều hành không ngồi “dịch từng lệnh” của mọi ứng dụng. Vai trò chủ yếu của nó là tạo và quản lý ngữ cảnh thực thi, phân phối tài nguyên, điều phối công việc và cung cấp giao diện truy cập các năng lực của máy.

### 1.3. Điểm giống nhau cốt lõi

Dù tổ chức khác nhau, cả hai mô hình đều cần:

- Một cách đưa hệ thống từ trạng thái chưa chạy đến **mã khởi đầu**.
- Quy tắc xác định **mã và dữ liệu nằm ở đâu**, bộ nhớ được sử dụng thế nào.
- Cách CPU chuyển qua lại giữa các bước xử lý, nhận sự kiện hoặc ngắt nếu hệ thống sử dụng chúng.
- Cơ chế truy cập những tài nguyên mà chương trình cần.
- Cách đối phó lỗi, dừng hoặc khởi động lại phù hợp với mục tiêu của hệ thống.

Các cơ chế trên thuộc phạm vi **hỗ trợ runtime** theo nghĩa chức năng. Chúng có thể do ứng dụng, thư viện, firmware hoặc hệ điều hành cung cấp; không bắt buộc phải tập trung trong một thành phần duy nhất mang tên “runtime”.

## 2. Vòng đời của chương trình khi chạy trực tiếp trên phần cứng

### 2.1. Từ lúc bật nguồn đến khi xử lý công việc

Một đường khởi động bare-metal điển hình có thể gồm những bước sau, nhưng thứ tự và thành phần cụ thể phụ thuộc kiến trúc phần cứng:

1. **Reset/bật nguồn:** bộ xử lý bắt đầu từ vị trí hoặc quy tắc khởi động do phần cứng quy định.
2. **Khởi tạo tối thiểu:** mã khởi động chuẩn bị những thành phần cần thiết, có thể gồm đồng hồ, vùng nhớ, stack, bảng vector ngắt và trạng thái ngoại vi.
3. **Chuẩn bị dữ liệu chương trình:** một số hệ thống sao chép dữ liệu có giá trị khởi tạo từ vùng lưu trữ sang RAM, thiết lập vùng dữ liệu ban đầu và gọi mã khởi tạo cần thiết.
4. **Chạy logic ứng dụng:** chương trình lặp xử lý, phản hồi ngắt hoặc thực hiện các tác vụ theo lịch riêng.
5. **Dừng, ngủ hoặc reset:** thiết bị có thể không có khái niệm “thoát tiến trình”; ứng dụng chạy cho đến khi chuyển trạng thái nguồn, reset hoặc bị thay thế.

Ví dụ ở mức ý tưởng, không thuộc ngôn ngữ cụ thể:

~~~text
khởi_tạo_bộ_nhớ_và_ngoại_vi()
thiết_lập_bộ_hẹn_giờ()

khi thiết_bị_đang_hoạt_động:
    dữ_liệu = đọc_cảm_biến()
    kết_quả = xử_lý(dữ_liệu)
    cập_nhật_đầu_ra(kết_quả)
    chờ_sự_kiện_hoặc_chu_kỳ_tiếp_theo()
~~~

Đoạn giả mã không ngụ ý mọi chương trình bare-metal đều có vòng lặp vô hạn. Một số tác vụ có thể chỉ chạy khi được kích hoạt bởi **ngắt** (*interrupt*), kết thúc rồi trả quyền điều khiển cho trạng thái chờ; những tác vụ khác có thể đặt thiết bị vào chế độ ngủ để tiết kiệm năng lượng.

### 2.2. Truy cập tài nguyên gần với phần cứng

Trong mô hình này, chương trình có thể điều khiển ngoại vi thông qua **thanh ghi thiết bị** được ánh xạ vào không gian địa chỉ (*memory-mapped I/O*), lệnh đặc thù của CPU hoặc các giao diện phần cứng được cung cấp. Ví dụ, để bật một chân tín hiệu, mã có thể cần cấu hình thanh ghi chế độ của chân và ghi giá trị vào thanh ghi xuất tín hiệu.

Nhưng “gần phần cứng” **không đồng nghĩa mọi ứng dụng bare-metal đều trực tiếp ghi thanh ghi**. Chương trình vẫn có thể gọi thư viện điều khiển phần cứng (*hardware abstraction layer*, HAL) để tránh lặp lại các thao tác phức tạp và phụ thuộc từng loại chip.

Việc không có hệ điều hành cũng không tự tạo ra cơ chế bảo vệ bộ nhớ hoặc cách ly lỗi. Nếu phần cứng cung cấp đơn vị bảo vệ bộ nhớ (*MPU*) hoặc quản lý bộ nhớ (*MMU*), phần mềm bare-metal vẫn có thể chủ động cấu hình chúng; nếu không sử dụng, một lần ghi sai địa chỉ có thể tác động trực tiếp đến vùng nhớ khác.

### 2.3. Ngắt, đồng thời và thời gian

Bare-metal không có nghĩa chỉ làm được **một việc**. Hệ thống có thể dùng ngắt, nhiều lõi xử lý, DMA (truyền dữ liệu trực tiếp), vòng lặp sự kiện hoặc bộ lập lịch tự viết. Tuy nhiên, ai thiết kế phần mềm phải tự quyết định cách những hoạt động này phối hợp, chia sẻ dữ liệu và tránh xung đột.

Ví dụ: chương trình đọc cảm biến trong vòng lặp chính, nhưng bộ hẹn giờ phát ngắt để lấy mẫu đúng thời điểm. Nếu cả trình xử lý ngắt và vòng lặp chính cùng cập nhật một biến, phải có quy tắc đồng bộ phù hợp để tránh đọc trạng thái không nhất quán.

**Không có hệ điều hành chưa chắc đã bảo đảm thời gian đáp ứng chính xác.** Độ trễ còn phụ thuộc ngắt bị khóa bao lâu, thiết bị ngoại vi, bộ nhớ, thuật toán và những hoạt động cạnh tranh tài nguyên. Dù kiến trúc bare-metal có thể giúp kiểm soát đường xử lý, tính thời gian thực vẫn cần được thiết kế và kiểm chứng.

## 3. Vòng đời của ứng dụng chạy trong hệ điều hành

### 3.1. Hệ điều hành chuẩn bị ngữ cảnh thực thi

Trước khi ứng dụng thông thường bắt đầu, hệ điều hành đã khởi động nhân và chuẩn bị các cơ chế nền tảng. Khi người dùng hoặc một dịch vụ yêu cầu mở chương trình, hệ điều hành thường:

1. Tạo hoặc kích hoạt **tiến trình** cùng các thông tin quản lý liên quan.
2. Nạp hoặc ánh xạ các thành phần cần thiết vào không gian địa chỉ của tiến trình; chuẩn bị stack, dữ liệu và phụ thuộc phù hợp.
3. Thiết lập quyền truy cập, tài nguyên ban đầu, các tham số và thông tin môi trường.
4. Cung cấp khả năng thực thi thông qua bộ lập lịch; CPU bắt đầu xử lý các chỉ thị của ứng dụng.
5. Khi ứng dụng thoát hoặc bị dừng, ghi nhận kết quả và thu hồi những tài nguyên thuộc trách nhiệm của hệ điều hành.

Đây là luồng **khái quát**. Hệ thống có thể chia sẻ thành phần giữa các tiến trình, nạp theo nhu cầu hoặc sử dụng các mô hình ứng dụng khác; không phải mọi phần mềm trên hệ điều hành đều được khởi động theo cách giống hệt nhau.

### 3.2. Ứng dụng yêu cầu dịch vụ như thế nào?

Ứng dụng thông thường không tự ý điều khiển mọi thiết bị hoặc thay đổi cơ chế bảo vệ của máy. Khi cần dùng tài nguyên được quản lý, nó gọi **API**; API có thể dẫn đến **lời gọi hệ thống** (*system call*) để yêu cầu nhân xử lý một thao tác đặc quyền.

~~~text
Ứng dụng muốn đọc một tệp
       │
       ▼
Gọi thao tác đọc của thư viện hoặc API
       │
       ▼
Khi cần, chuyển sang lời gọi hệ thống
       │
       ▼
Nhân hệ điều hành kiểm tra quyền / trạng thái
       │
       ▼
Hệ thống tệp, bộ đệm, driver và thiết bị
       │
       ▼
Dữ liệu hoặc lỗi được trả về cho ứng dụng
~~~

Không phải **mọi lời gọi thư viện** đều dẫn đến lời gọi hệ thống. Phép tính số học, nhiều thao tác xử lý dữ liệu hoặc truy cập bộ nhớ đã được ánh xạ hợp lệ có thể thực hiện hoàn toàn ở không gian người dùng. Ngược lại, một thao tác đọc tệp có thể được phục vụ từ bộ đệm mà không cần truy cập thiết bị vật lý ngay lúc đó.

Giả mã cho một tác vụ chạy trong hệ điều hành:

~~~text
tệp = mở_tệp_đầu_vào(đường_dẫn)
nếu mở_thất_bại:
    ghi_nhận_lỗi_và_kết_thúc()

dữ_liệu = đọc(tệp)
đóng(tệp)
kết_quả = tính_toán(dữ_liệu)
ghi_tệp_kết_quả(kết_quả)
kết_thúc_với_trạng_thái_phù_hợp()
~~~

Nhìn từ ứng dụng, đây là các thao tác với tệp. Nhìn từ phía môi trường thực thi, hệ điều hành có thể đã quản lý quyền truy cập, ánh xạ dữ liệu, bộ đệm, lịch CPU và xử lý lỗi của thiết bị.

### 3.3. Cách ly và chia sẻ tài nguyên

Một hệ điều hành đa nhiệm thông thường cho phép nhiều tiến trình cùng hoạt động theo thời gian. **Bộ lập lịch** quyết định tiến trình/luồng nào có cơ hội dùng CPU. **Cơ chế quản lý bộ nhớ** có thể tạo không gian địa chỉ riêng để một tiến trình không tự do đọc/ghi bộ nhớ của tiến trình khác. **Quyền truy cập** kiểm soát việc sử dụng tệp, thiết bị và các năng lực nhạy cảm.

Các khả năng này là **cơ chế** chứ không phải bảo đảm tuyệt đối: mức cách ly phụ thuộc phần cứng, kiến trúc hệ điều hành, cấu hình và các lỗ hổng có thể tồn tại. Ứng dụng vẫn phải xử lý lỗi cấp phát, hết bộ nhớ, thiếu quyền, giới hạn tài nguyên, tín hiệu dừng hoặc truy cập mạng thất bại.

Trong mô hình này, ứng dụng thường có **vòng đời tiến trình**: bắt đầu, thực thi, có thể chờ, tiếp tục và kết thúc. Với máy chủ chạy lâu dài, tiến trình có thể tồn tại qua rất nhiều yêu cầu; mỗi yêu cầu chỉ là một phần công việc bên trong thời gian chạy của tiến trình.

## 4. So sánh theo những trách nhiệm runtime

| Khía cạnh | Chạy trực tiếp trên phần cứng | Ứng dụng chạy trong hệ điều hành |
|---|---|---|
| **Khởi động** | Mã khởi động/firmware chuẩn bị trạng thái, rồi chuyển cho chương trình | Hệ điều hành đã khởi động, tạo ngữ cảnh cho ứng dụng và chuyển quyền thực thi |
| **Đơn vị quản lý** | Thường là toàn bộ chương trình trên thiết bị; có thể tự tổ chức nhiều tác vụ | Thường là tiến trình, luồng và các cơ chế tác vụ của hệ điều hành |
| **Truy cập ngoại vi** | Có thể dùng thanh ghi thiết bị, HAL hoặc driver tích hợp | Thường thông qua API, hệ điều hành và driver; quyền truy cập bị kiểm soát |
| **Bộ nhớ** | Ứng dụng và thành phần hỗ trợ chủ động bố trí, cấp phát, thu hồi; bảo vệ tùy phần cứng/cấu hình | Hệ điều hành hỗ trợ ánh xạ, cấp phát nền tảng, quyền và cách ly; ứng dụng vẫn phải quản lý cách sử dụng bộ nhớ của mình |
| **Điều phối** | Vòng lặp, ngắt, bộ hẹn giờ hoặc bộ lập lịch do phần mềm triển khai | Bộ lập lịch hệ điều hành cùng cơ chế điều phối bên trong ứng dụng |
| **Lỗi và sự cố** | Lỗi nghiêm trọng có thể làm cả thiết bị ngừng đáp ứng hoặc reset | Lỗi ứng dụng có thể được cô lập ở mức tiến trình, nhưng lỗi nhân/driver vẫn có thể ảnh hưởng toàn hệ thống |
| **Tài nguyên chung** | Tùy chương trình tự tổ chức chia sẻ và bảo vệ | Hệ điều hành cung cấp chính sách và cơ chế dùng chung |
| **Tính di động** | Thường gắn chặt với cấu hình phần cứng và giao diện ngoại vi | API/ABI và driver có thể che bớt chi tiết thiết bị, nhưng vẫn có phụ thuộc nền tảng |
| **Điều kiện thời gian** | Có thể kiểm soát đường xử lý trực tiếp hơn; vẫn phải phân tích độ trễ thực tế | Có thể có cạnh tranh lịch CPU và tác vụ hệ thống; một số OS/RTOS có cơ chế dành cho thời gian thực |
| **Chi phí tài nguyên** | Có thể tối giản bộ nhớ và thành phần nền | Chi phí quản lý, cách ly và dịch vụ thường lớn hơn, đổi lại nhiều khả năng dùng chung |
| **Cập nhật và bảo trì** | Thường cần cơ chế cập nhật, giám sát hoặc khôi phục được thiết kế riêng | Có thể sử dụng các cơ chế quản lý tiến trình, ghi log, gói phần mềm và cập nhật của nền tảng |

**Bảng so sánh diễn tả xu hướng, không phải định luật.** Một hệ thống bare-metal phức tạp vẫn có thể tiêu tốn nhiều tài nguyên; một hệ điều hành nhúng rất nhỏ vẫn có thể chạy trên thiết bị giới hạn. Việc có hay không có OS không tự quyết định tốc độ, độ an toàn hoặc khả năng đáp ứng thời gian thực.

## 5. Theo dấu cùng một công việc qua hai môi trường

Giả sử thiết bị cần **đọc nhiệt độ và bật quạt nếu vượt ngưỡng**.

### Phương án A: Chương trình bare-metal

~~~text
Bật nguồn
  → mã khởi động cấu hình RAM và ngoại vi
  → chương trình đặt lịch đọc cảm biến
  → ngắt hoặc vòng lặp kích hoạt đọc cảm biến
  → driver/HAL hoặc mã trực tiếp lấy giá trị thiết bị
  → chương trình kiểm tra nhiệt độ
  → ghi tín hiệu điều khiển quạt
  → tiếp tục chờ chu kỳ sau
~~~

Trách nhiệm runtime tập trung trong firmware và các thư viện hỗ trợ. Nếu cảm biến không phản hồi, chương trình cần có quy tắc xử lý như thử lại, báo lỗi hoặc đặt quạt về trạng thái an toàn. Nếu yêu cầu chính xác về thời điểm lấy mẫu, chương trình phải kiểm soát khả năng ngắt và thời gian hoàn thành của công việc khác.

### Phương án B: Ứng dụng trên hệ điều hành

~~~text
Hệ điều hành đã khởi động
  → khởi chạy tiến trình điều khiển
  → ứng dụng yêu cầu dữ liệu từ giao diện cảm biến
  → OS/driver cung cấp giá trị hoặc trả lỗi
  → tiến trình được lập lịch để xử lý dữ liệu
  → ứng dụng yêu cầu cập nhật trạng thái quạt
  → OS/driver chuyển yêu cầu tới thiết bị
  → ứng dụng chờ chu kỳ tiếp theo
~~~

Ở phương án này, hệ điều hành có thể cho ứng dụng cùng tồn tại với dịch vụ ghi log, giao diện người dùng hoặc truyền dữ liệu. Đổi lại, thiết kế cần tính đến quyền truy cập thiết bị, lịch CPU, chính sách năng lượng và khả năng dịch vụ nền ảnh hưởng đến độ trễ.

Hai phương án có cùng **mục tiêu nghiệp vụ**, nhưng ranh giới trách nhiệm khác nhau. Không phải “nhiệt độ” hay “ngưỡng bật quạt” quyết định có hệ điều hành; đó là quyết định kiến trúc môi trường thực thi.

## 6. Các ranh giới rất dễ nhầm

### 6.1. Hệ điều hành cũng chạy trên phần cứng

Trong lời nói thường ngày, ta có thể nghe “hệ điều hành chạy bare-metal”. Điều này có nghĩa **bản thân OS hoạt động trực tiếp trên máy vật lý**, khác với chạy bên trong máy ảo. Nhưng khi so sánh **mô hình runtime của ứng dụng**, “ứng dụng bare-metal” có nghĩa ứng dụng **không dựa vào một hệ điều hành để được quản lý thực thi**. Hai cách dùng này nói về **đối tượng khác nhau**.

Vì thế, việc nhân OS có mã truy cập phần cứng trực tiếp **không biến tất cả ứng dụng do OS quản lý thành ứng dụng bare-metal**.

### 6.2. Firmware và bootloader không tự động là hệ điều hành

**Firmware** là phần mềm gắn với thiết bị hoặc nền tảng phần cứng, thường đảm nhiệm khởi tạo và các chức năng mức thấp. **Bootloader** là thành phần giúp tìm, chuẩn bị và chuyển quyền cho phần mềm cần chạy tiếp theo. Một chương trình bare-metal vẫn có thể khởi động qua chúng. Chỉ khi có các cơ chế quản lý thực thi theo mô hình hệ điều hành phù hợp, ta mới nói đến một lớp OS; sự tồn tại của firmware/bootloader đơn thuần chưa đủ để kết luận như vậy.

### 6.3. RTOS vẫn là một hệ điều hành

**Hệ điều hành thời gian thực** (*real-time operating system*, RTOS) thường cung cấp tác vụ, lập lịch, đồng bộ hoặc các API hỗ trợ ràng buộc thời gian. Nó có thể rất nhỏ và chạy trên vi điều khiển, nhưng ứng dụng dựa vào RTOS vẫn **đang dùng một lớp hệ điều hành**.

Không nên đánh đồng “chạy trên vi điều khiển” với “bare-metal không OS”. Cũng không nên kết luận mọi phần mềm dùng RTOS đều tự động đáp ứng hạn chót; điều đó phụ thuộc cách thiết kế, cấu hình, tải và kiểm chứng.

### 6.4. Máy ảo và container là những lớp khác

Một **máy ảo hệ thống** có thể cung cấp phần cứng ảo để một hệ điều hành khách khởi động và quản lý ứng dụng. Ứng dụng trong hệ điều hành khách vẫn chạy **dưới OS**, dù phần cứng được ảo hóa.

**Container** phổ biến là cách đóng gói, cô lập và phân phối ứng dụng dựa trên cơ chế của nhân hệ điều hành. Ứng dụng bên trong container vẫn phụ thuộc vào một nhân OS; container không làm ứng dụng trở thành bare-metal.

Một nền tảng có thể kết hợp **phần cứng → lớp ảo hóa → OS → container → ứng dụng**. Càng nhiều lớp không nhất thiết càng chậm trong mọi tác vụ, và số lớp tự nó không thể thay thế việc đo độ trễ, tài nguyên hoặc năng lực cách ly thực tế.

### 6.5. Bộ runtime của ứng dụng không đồng nghĩa với hệ điều hành

Ứng dụng chạy trong OS có thể mang theo thư viện cấp phát bộ nhớ, bộ xử lý sự kiện, bộ thông dịch hoặc máy ảo thực thi. Đây là các **thành phần hỗ trợ runtime của ứng dụng**, còn OS tiếp tục cung cấp nhiều dịch vụ nền tảng bên dưới.

Ở bare-metal cũng có thể có thư viện khởi tạo, xử lý ngắt, quản lý vùng nhớ hay điều phối nhiệm vụ. Do đó **có runtime không đồng nghĩa với có hệ điều hành**, và **có hệ điều hành không đồng nghĩa mọi dịch vụ runtime đều do OS cung cấp**.

## 7. Chọn môi trường dựa trên yêu cầu của hệ thống

Không có lựa chọn tốt nhất cho mọi chương trình. Khi xác định chương trình cần chạy trực tiếp hay chạy dưới OS, hãy làm rõ những câu hỏi sau:

| Câu hỏi thiết kế | Hàm ý đối với quyết định |
|---|---|
| Bộ nhớ, năng lượng và tài nguyên xử lý có hạn chế đến mức nào? | Mô hình tối giản có thể phù hợp khi giới hạn rất chặt; cần đo chi phí toàn hệ thống. |
| Có cần chạy nhiều ứng dụng độc lập hoặc chia sẻ thiết bị không? | OS thường giúp tổ chức tiến trình, quyền và tài nguyên chung. |
| Có phải tuân thủ hạn chót xử lý cụ thể không? | Phải đánh giá đường xử lý, ngắt, lập lịch và độ trễ xấu nhất; có thể dùng bare-metal hoặc nền tảng có năng lực thời gian thực. |
| Có cần giao diện tệp, mạng, lưu trữ hay nhiều loại driver không? | Một OS có thể giảm lượng mã nền tảng ứng dụng phải tự phát triển. |
| Rủi ro lỗi ở một thành phần có được phép ảnh hưởng toàn thiết bị không? | Cần xét cơ chế cách ly phần cứng, phần mềm, giám sát và khôi phục. |
| Phần mềm có phải dễ chuyển giữa nhiều phần cứng không? | API và lớp trừu tượng có thể giúp giảm phụ thuộc chi tiết thiết bị. |
| Ai bảo trì driver, cập nhật, bảo mật, kiểm thử và khôi phục lỗi? | Cần tính tổng chi phí phát triển và vận hành, thay vì chỉ kích thước mã ban đầu. |

Ví dụ, bộ điều khiển một chức năng với chu kỳ rõ ràng và ngân sách bộ nhớ nhỏ có thể thích hợp với firmware bare-metal. Một máy chủ cần mạng, tệp, giám sát, nhiều tiến trình và bảo vệ tài nguyên thường hưởng lợi từ OS. Hệ thống điều khiển phức tạp có yêu cầu thời gian thực có thể chọn RTOS hoặc kiến trúc kết hợp tùy mức độ ràng buộc.

## 8. Xác định lỗi phát sinh ở lớp nào

Khi chương trình gặp sự cố, việc xác định lớp chịu trách nhiệm giúp tìm nguyên nhân nhanh hơn:

| Triệu chứng | Bare-metal: nơi cần kiểm tra | Dưới OS: nơi cần kiểm tra |
|---|---|---|
| Không bắt đầu xử lý sau khi bật nguồn hoặc gọi chạy | Vector reset, chuỗi khởi động, đồng hồ, bộ nhớ, cấu hình chip | Khởi động hệ thống, đường dẫn chương trình, bộ nạp, quyền, phụ thuộc |
| Thiết bị không phản hồi | Thanh ghi, nối dây, cấu hình ngoại vi, driver/HAL, ngắt | Quyền, API, driver, trạng thái thiết bị, giao diện hệ thống |
| Kết quả bị hỏng khi nhiều tác vụ hoạt động | Truy cập dùng chung giữa ngắt/vòng lặp/lõi, thứ tự bộ nhớ | Tranh chấp dữ liệu giữa luồng/tiến trình, đồng bộ, lỗi ứng dụng |
| Chậm hoặc bỏ lỡ thời điểm xử lý | Ngắt bị che, tác vụ lâu, thiết bị/bộ nhớ, thiết kế bộ lập lịch riêng | Lập lịch, tải hệ thống, I/O, chính sách ưu tiên, các điểm chờ |
| Chương trình dừng đột ngột | Lỗi truy cập bộ nhớ, watchdog, lỗi nguồn, ngắt/ngoại lệ | Lỗi tiến trình, thiếu tài nguyên, tín hiệu, lỗi OS/driver hoặc phần cứng |

Không nên khẳng định nguyên nhân chỉ từ triệu chứng. Cùng hiện tượng “đọc cảm biến chậm” có thể xuất phát từ thiết bị, giao tiếp, thuật toán hoặc điều phối tác vụ ở bất kỳ mô hình nào. Cách làm tốt là **ghi nhận đường đi của thao tác**, xác định nơi thời gian bị tiêu tốn, và đo trên môi trường thực.

## 9. Tự kiểm tra

**Câu 1.** Một chương trình dùng bootloader để khởi động, sau đó tự đọc thiết bị và xử lý ngắt, không có OS quản lý ứng dụng. Nó có phải bare-metal không?

**Trả lời:** Có, theo cách phân loại môi trường thực thi của ứng dụng. Bootloader không tự động biến môi trường thành OS-hosted.

**Câu 2.** Hệ điều hành có phải thông dịch từng lệnh máy của chương trình đang chạy không?

**Trả lời:** Không. CPU vẫn trực tiếp thực hiện chỉ thị. OS quản lý ngữ cảnh, tài nguyên, quyền và cung cấp các giao diện dịch vụ khi cần.

**Câu 3.** Một chương trình bare-metal không dùng OS có thể xử lý ngắt và nhiều tác vụ không?

**Trả lời:** Có. Chương trình có thể dùng cơ chế phần cứng và bộ lập lịch tự triển khai; cần tự thiết kế việc phối hợp và đồng bộ.

**Câu 4.** Ứng dụng chạy trên RTOS nhỏ trong vi điều khiển có phải là bare-metal không OS không?

**Trả lời:** Không, nếu ứng dụng dựa vào RTOS để quản lý thực thi. Kích thước phần cứng không quyết định sự tồn tại của OS.

**Câu 5.** Ứng dụng chạy trong container có bỏ qua hệ điều hành không?

**Trả lời:** Không. Container thường dựa vào cơ chế nhân OS để chạy và cô lập ứng dụng.

**Câu 6.** Mô hình nào luôn nhanh và đáp ứng thời gian thực tốt hơn?

**Trả lời:** Không thể kết luận chỉ từ tên mô hình. Phải xét yêu cầu thời gian, đường xử lý thực tế, ngắt, lập lịch, phần cứng, thuật toán và đo kiểm ở điều kiện tải phù hợp.

**Ghi nhớ:** Điểm khác biệt chính giữa hai môi trường là **ranh giới trách nhiệm**. Khi ứng dụng chạy trực tiếp trên phần cứng, phần mềm của thiết bị tự gánh phần lớn trách nhiệm thiết lập và vận hành. Khi ứng dụng chạy dưới hệ điều hành, OS cung cấp nhiều cơ chế chung để tạo ngữ cảnh thực thi, điều phối và bảo vệ tài nguyên. Cả hai đều có **thời gian chạy** và những **cơ chế hỗ trợ runtime**, dù các cơ chế đó được đặt ở những lớp khác nhau.
