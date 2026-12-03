# Bộ đếm lệnh và tiến trình thực hiện các lệnh

## 1. Chương trình tiến lên như thế nào khi chạy?

Một chương trình có thể chứa rất nhiều lệnh, nhưng tại mỗi thời điểm một ngữ cảnh thực thi chỉ tiếp tục từ một vị trí xác định theo quy tắc của môi trường. Hệ thống cần biết **lệnh hoặc thao tác nào sẽ được thực hiện tiếp theo**, cách đọc lệnh đó và cách cập nhật trạng thái sau khi thực hiện. Khái niệm cốt lõi dùng để mô tả vị trí tiếp theo này là **bộ đếm lệnh (program counter, PC)**, còn thường được gọi là **con trỏ lệnh (instruction pointer, IP)**.

Hãy hình dung một chương trình xử lý lần lượt ba bước: đọc dữ liệu, tính kết quả rồi xuất kết quả. Khi chạy bình thường, nó đi từ bước đầu tới bước sau. Nếu gặp điều kiện rẽ nhánh, vị trí tiếp theo có thể chuyển sang một đoạn khác. Nếu gọi một thủ tục, chương trình tạm chuyển sang thực hiện phần việc được gọi rồi quay lại vị trí tiếp tục. Bộ đếm lệnh là một phần quan trọng của trạng thái giúp môi trường duy trì luồng thực thi đó.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, độc lập với một ngôn ngữ lập trình cụ thể. Vì vậy, bài này giải thích bộ đếm lệnh ở mức khái niệm, từ bộ xử lý vật lý đến máy ảo và bộ thông dịch. Cách biểu diễn và cập nhật PC có thể khác nhau giữa các kiến trúc, nhưng nhu cầu xác định bước thực thi tiếp theo vẫn tồn tại.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của bộ đếm lệnh trong trạng thái thực thi.
2. Mô tả chu trình lấy lệnh, giải mã và thực hiện ở mức khái niệm.
3. Giải thích vì sao lệnh tuần tự, rẽ nhánh, gọi và trả về làm thay đổi vị trí lệnh tiếp theo theo những cách khác nhau.
4. Phân biệt PC của bộ xử lý, vị trí lệnh của máy ảo và vị trí thực thi của bộ thông dịch.
5. Phân biệt trạng thái lệnh của một luồng với việc hệ điều hành lập lịch tiến trình hoặc luồng.

## 2. Bộ đếm lệnh là gì?

**Bộ đếm lệnh** là thành phần trạng thái thực thi dùng để xác định vị trí lệnh tiếp theo mà một ngữ cảnh thực thi sẽ xử lý theo mô hình đang xét. Trong CPU, PC thường là một thanh ghi kiến trúc hoặc trạng thái tương đương do bộ xử lý quản lý. Trong máy ảo, nó có thể là một chỉ số hoặc offset trỏ tới lệnh bytecode tiếp theo. Trong bộ thông dịch, nó có thể là vị trí trong luồng lệnh, cây cú pháp, cấu trúc trung gian hoặc một trạng thái điều khiển khác.

Điểm quan trọng là PC không nhất thiết là một bộ đếm số học đơn giản. Nó biểu diễn **vị trí tiếp tục thực thi**, và vị trí đó có thể thay đổi theo:

- Kích thước và cách mã hóa lệnh.
- Lệnh hiện tại có thực hiện tuần tự hay chuyển điều khiển.
- Việc gọi thủ tục hoặc trả về.
- Sự kiện ngoại lệ, ngắt hoặc cơ chế xử lý đặc biệt của môi trường.
- Mô hình thực thi của CPU, máy ảo hoặc bộ thông dịch.

### 2.1. PC thường chỉ tới lệnh tiếp theo, không phải số dòng mã nguồn

Trong nhiều mô hình, PC chỉ tới địa chỉ hoặc vị trí của lệnh sẽ được lấy/diễn giải tiếp. Nó không phải số dòng trong tệp mã nguồn. Một dòng nguồn có thể tạo ra nhiều lệnh; nhiều dòng nguồn có thể được tối ưu thành ít lệnh; và lệnh máy có thể không còn ánh xạ trực tiếp tới dòng nguồn ban đầu.

Ví dụ:

~~~text
Mã nguồn khái niệm:
    total = quantity * unitPrice

Một dạng lệnh trung gian có thể là:
    LOAD quantity
    LOAD unitPrice
    MULTIPLY
    STORE total
~~~

Một câu lệnh nguồn đã trở thành nhiều thao tác thực thi. Vì vậy, khi debugger hiển thị vị trí hiện tại theo dòng mã nguồn, nó thường đang dùng thông tin ánh xạ giữa mã nguồn và lệnh đã sinh; đó không phải bản thân PC chứa số dòng.

### 2.2. PC thuộc về ngữ cảnh thực thi

Để tiếp tục một luồng thực thi, hệ thống cần nhiều trạng thái hơn PC:

| Thành phần trạng thái | Vai trò khái quát |
| --- | --- |
| **PC/IP** | Xác định vị trí lệnh tiếp theo. |
| **Thanh ghi và trạng thái tính toán** | Giữ toán hạng, kết quả trung gian và trạng thái kiến trúc. |
| **Cờ/trạng thái điều kiện** | Lưu kết quả so sánh hoặc điều kiện mà một số lệnh điều khiển sử dụng. |
| **Stack hoặc cấu trúc gọi** | Hỗ trợ lời gọi, địa chỉ quay về và dữ liệu của các lần gọi đang hoạt động. |
| **Trạng thái bộ nhớ/ngữ cảnh** | Xác định không gian địa chỉ, vùng dữ liệu và tài nguyên mà lệnh có thể truy cập. |

PC chỉ có ý nghĩa khi được hiểu cùng với ngữ cảnh tương ứng. Cùng một giá trị địa chỉ có thể trỏ tới nội dung khác nhau trong hai không gian địa chỉ hoặc hai module khác nhau.

## 3. Chu trình lấy lệnh, giải mã và thực hiện

Ở mức khái niệm, CPU thực hiện một chu trình gồm ba hoạt động:

1. **Lấy lệnh (fetch):** lấy biểu diễn lệnh tại vị trí mà PC xác định.
2. **Giải mã (decode):** xác định thao tác và các toán hạng hoặc tài nguyên liên quan.
3. **Thực hiện (execute):** thực hiện thao tác, tạo kết quả và cập nhật trạng thái.

Sau đó hệ thống xác định vị trí tiếp theo và tiếp tục chu trình.

~~~text
            +--------------------+
            | PC xác định vị trí |
            | lệnh tiếp theo     |
            +---------+----------+
                      |
                      v
            +--------------------+
            | FETCH              |
            | Lấy biểu diễn lệnh |
            +---------+----------+
                      |
                      v
            +--------------------+
            | DECODE             |
            | Giải mã thao tác    |
            +---------+----------+
                      |
                      v
            +--------------------+
            | EXECUTE            |
            | Thực hiện thao tác |
            +---------+----------+
                      |
                      v
            +--------------------+
            | Cập nhật trạng thái|
            | và PC              |
            +---------+----------+
                      |
                      +---------> Lặp lại
~~~

Đây là mô hình giảng giải, không mô tả đầy đủ vi kiến trúc của CPU hiện đại. Trên bộ xử lý thực, lấy lệnh, giải mã và thực hiện có thể được chia thành nhiều giai đoạn, chồng lấp hoặc thực hiện theo thứ tự nội bộ khác nhau. Nhưng kết quả quan sát được vẫn phải tuân theo ngữ nghĩa kiến trúc mà chương trình dựa vào.

### 3.1. PC tiến tuần tự

Nếu lệnh hiện tại không thay đổi luồng điều khiển, vị trí tiếp theo thường là lệnh kế tiếp theo định dạng lệnh.

~~~text
Vị trí  Lệnh
  100   LOAD R1, 5
  104   ADD R1, 2
  108   STORE result, R1
  112   RETURN
~~~

Trong ví dụ minh họa này, mỗi lệnh chiếm 4 đơn vị địa chỉ. Nếu thực hiện tuần tự, PC đi từ 100 tới 104, rồi 108, rồi 112. Con số này chỉ để minh họa; độ dài lệnh thật có thể cố định hoặc thay đổi tùy bộ lệnh.

Với một định dạng có độ dài lệnh biến đổi, PC thường được cập nhật dựa trên vị trí bắt đầu và độ dài lệnh vừa đọc, hoặc thông tin giải mã tương đương. Không thể mặc định lúc nào cũng cộng một hoặc cộng một số byte cố định.

### 3.2. Lệnh thực hiện có thể thay đổi PC

Không phải mọi lệnh đều tiếp tục ngay sau vị trí hiện tại. Lệnh nhảy, gọi, trả về, ngoại lệ hoặc cơ chế điều khiển đặc biệt có thể làm PC chuyển sang một vị trí khác. Vì vậy, cách nói “PC luôn tăng sau mỗi lệnh” là quá đơn giản.

## 4. Thực hiện tuần tự và rẽ nhánh

### 4.1. Luồng tuần tự

Với luồng lệnh tuần tự, hệ thống thực hiện lệnh theo thứ tự được biểu diễn:

~~~text
PC -> Lệnh A -> Lệnh B -> Lệnh C -> Lệnh D
~~~

Đây là trường hợp đơn giản nhất. Không có quyết định chuyển sang vị trí khác, nên sau mỗi lệnh hệ thống chọn vị trí tiếp theo theo quy tắc tuần tự.

### 4.2. Nhảy vô điều kiện

Một lệnh nhảy vô điều kiện yêu cầu tiếp tục từ một đích đã xác định:

~~~text
Vị trí  Lệnh
  200   LOAD R1, 1
  204   JUMP 300
  208   LOAD R1, 9
  300   STORE result, R1
~~~

Khi lệnh tại vị trí 204 được thực hiện, PC chuyển đến vị trí 300. Lệnh tại 208 không được thực hiện trong luồng điều khiển này.

### 4.3. Nhảy có điều kiện

Nhảy có điều kiện chọn một trong các luồng tiếp theo dựa trên trạng thái điều kiện:

~~~text
Vị trí  Lệnh
  400   COMPARE R1, 0
  404   JUMP_IF_ZERO 420
  408   CALL processNonZero
  412   JUMP 430
  420   CALL processZero
  424   JUMP 430
  430   CONTINUE
~~~

Nếu kết quả so sánh cho biết R1 bằng 0, PC chuyển tới 420. Nếu điều kiện sai, luồng tiếp tục ở 408. Cả hai nhánh sau đó có thể hội tụ tại 430.

Điều kiện nhánh có thể dựa vào cờ trạng thái, kết quả so sánh, giá trị thanh ghi hoặc trạng thái của bộ máy thực thi. Cách mã hóa cụ thể phụ thuộc bộ lệnh và môi trường.

### 4.4. Vòng lặp cũng là sự kết hợp của nhánh

Một vòng lặp không nhất thiết là một loại cơ chế đặc biệt ở mức CPU. Ở mức lệnh, nó thường được biểu diễn bằng kiểm tra điều kiện, thân lặp và lệnh chuyển điều khiển quay lại:

~~~text
START:
    CHECK remainingItems
    JUMP_IF_ZERO END
    PROCESS_ONE_ITEM
    DECREASE remainingItems
    JUMP START
END:
    CONTINUE
~~~

Luồng điều khiển quay về START cho tới khi điều kiện kết thúc đúng. Một trình biên dịch hoặc máy ảo có thể dùng các lệnh khác để biểu diễn cùng cấu trúc, nhưng bản chất là chọn vị trí tiếp tục theo điều kiện.

## 5. Gọi và trả về: chuyển luồng rồi quay lại

Một chương trình thường chia công việc thành các thủ tục, hàm hoặc đơn vị thực thi có thể gọi lại. Khi gọi, hệ thống cần biết **đích cần chuyển tới** và **vị trí sẽ tiếp tục sau khi công việc được gọi hoàn tất**.

### 5.1. Lời gọi

Một thao tác gọi thường thực hiện hai việc ở mức khái niệm:

- Lưu hoặc duy trì thông tin cần thiết để quay về sau lời gọi.
- Chuyển PC tới điểm bắt đầu của phần được gọi.

Thông tin quay về thường được gọi là **địa chỉ trả về (return address)**. Nó có thể được lưu trên stack, trong một thanh ghi, trong cấu trúc điều khiển của máy ảo hoặc theo một quy ước khác.

### 5.2. Trả về

Khi phần được gọi kết thúc, thao tác trả về khôi phục vị trí tiếp tục từ thông tin địa chỉ trả về. Một lời gọi lồng nhau có thể tạo ra nhiều địa chỉ trả về đang chờ:

~~~text
Đoạn chính
   |
   | CALL A
   v
Thủ tục A
   |
   | CALL B
   v
Thủ tục B
   |
   | RETURN
   v
Tiếp tục trong A
   |
   | RETURN
   v
Tiếp tục đoạn chính
~~~

Mỗi lần gọi cần duy trì đúng ngữ cảnh quay về. Nếu thông tin này bị ghi sai hoặc stack bị hỏng, chương trình có thể quay về vị trí không hợp lệ hoặc biểu hiện lỗi nghiêm trọng.

### 5.3. Stack frame và PC là hai khái niệm liên quan nhưng khác nhau

**PC** xác định vị trí lệnh tiếp theo. **Stack frame** thường lưu dữ liệu phục vụ một lần gọi đang hoạt động, có thể gồm tham số, biến cục bộ, địa chỉ trả về hoặc thông tin quản lý khác tùy quy ước.

Không phải mọi hệ thống đều lưu địa chỉ trả về trên stack theo cùng một cách. Một số kiến trúc dùng thanh ghi liên kết hoặc cơ chế riêng; máy ảo có thể lưu trạng thái trong cấu trúc frame do bộ máy thực thi quản lý. Điểm chung là hệ thống phải duy trì đủ thông tin để tiếp tục đúng sau khi phần được gọi hoàn tất.

## 6. Bộ đếm lệnh trong các mô hình thực thi khác nhau

Khái niệm PC có thể xuất hiện ở nhiều lớp. Không nên đồng nhất PC của CPU vật lý với vị trí lệnh mà một máy ảo đang diễn giải.

| Mô hình | PC hoặc vị trí tương đương | Thành phần cập nhật |
| --- | --- | --- |
| **CPU thực thi mã native** | Trạng thái địa chỉ lệnh kiến trúc | Bộ xử lý theo ngữ nghĩa bộ lệnh. |
| **Máy ảo thực thi bytecode** | Chỉ số hoặc offset trong luồng bytecode/module | Bộ máy thực thi ảo. |
| **Bộ thông dịch** | Vị trí trong luồng token, cấu trúc lệnh hoặc trạng thái điều khiển | Logic thông dịch. |
| **Runtime có biên dịch lúc chạy** | Có thể có vị trí bytecode và vị trí mã máy đã sinh | Bộ thông dịch, bộ biên dịch động và mã native phối hợp. |

### 6.1. CPU thực thi mã native

Với mã native, PC kiến trúc thường biểu diễn địa chỉ lệnh trong không gian địa chỉ của tiến trình hoặc ngữ cảnh thực thi. Bộ xử lý lấy lệnh từ vùng mã, giải mã và thực hiện theo tập lệnh được hỗ trợ.

Trong một số kiến trúc, PC được cập nhật theo địa chỉ lệnh kế tiếp; trong kiến trúc khác, cách quan sát hoặc giá trị PC trong một số ngữ cảnh có thể tuân theo quy ước riêng. Do đó, khi phân tích dump hoặc debugger, cần hiểu ngữ nghĩa PC của kiến trúc thay vì giả định mọi nền tảng hiển thị cùng một giá trị.

### 6.2. Máy ảo và bytecode

Máy ảo có thể thực thi một luồng lệnh riêng, không phải lệnh CPU trực tiếp. PC của máy ảo có thể là chỉ số lệnh hoặc offset bytecode. Mỗi thao tác bytecode được giải mã và thực hiện bởi bộ máy ảo, sau đó vị trí bytecode được cập nhật.

Khi máy ảo chạy trên CPU vật lý, vẫn có một PC của CPU cho mã native đang thực thi máy ảo. Như vậy có thể đồng thời tồn tại:

- PC của CPU, trỏ vào mã máy của bộ máy ảo hoặc mã đã biên dịch.
- PC của máy ảo, trỏ vào lệnh bytecode của chương trình khách.

Hai vị trí này phục vụ hai tầng thực thi khác nhau.

### 6.3. Bộ thông dịch

Một bộ thông dịch có thể duy trì chỉ số lệnh trong một danh sách thao tác, con trỏ vào luồng token hoặc trạng thái trong cây cú pháp. Nó đọc cấu trúc tiếp theo, quyết định thao tác, thực hiện và cập nhật vị trí tương ứng.

Không phải bộ thông dịch nào cũng có một biến duy nhất mang tên PC. Một số dùng stack máy ảo, iterator, continuation hoặc cấu trúc điều khiển khác. Dù cách triển khai khác nhau, bộ thông dịch vẫn cần biểu diễn **đang thực hiện phần nào và sẽ tiếp tục ở đâu**.

### 6.4. Biên dịch động và tối ưu lúc chạy

Một runtime có thể chuyển bytecode hoặc biểu diễn trung gian thành mã native khi chương trình chạy. Khi đó, việc ánh xạ giữa vị trí lệnh mức ảo và vị trí mã máy có thể phức tạp hơn:

- Một đoạn bytecode có thể được biên dịch thành một vùng mã native.
- Một thao tác mức cao có thể trở thành nhiều lệnh máy.
- Tối ưu hóa có thể gộp, loại bỏ hoặc sắp xếp lại thao tác khi vẫn bảo toàn ngữ nghĩa quan sát được.
- Khi cần báo lỗi hoặc gỡ lỗi, runtime có thể cần ánh xạ ngược từ mã native về vị trí mức nguồn hoặc bytecode.

Vì vậy, PC ở một tầng không nhất thiết tương ứng một-một với PC ở tầng khác.

## 7. Một PC cho mỗi luồng thực thi

Trong hệ điều hành đa nhiệm, cần phân biệt **tiến trình** và **luồng (thread)**. Tiến trình thường sở hữu không gian địa chỉ và tài nguyên; mỗi luồng có trạng thái thực thi riêng để có thể tạm dừng và tiếp tục độc lập.

Trạng thái của một luồng thường bao gồm PC, thanh ghi, stack và thông tin điều khiển cần thiết. Hai luồng trong cùng một tiến trình có thể đang ở hai vị trí lệnh khác nhau dù chia sẻ nhiều vùng bộ nhớ.

~~~text
                 TIẾN TRÌNH
        Không gian địa chỉ và tài nguyên chung
        +-----------------------------------+
        |                                   |
        |   LUỒNG A           LUỒNG B        |
        |   PC_A              PC_B          |
        |   Registers_A       Registers_B   |
        |   Stack_A           Stack_B       |
        |                                   |
        +-----------------------------------+
~~~

Không nên nói rằng toàn bộ tiến trình chỉ có một PC duy nhất trong hệ thống đa luồng. Mỗi luồng cần trạng thái thực thi riêng. Khi một luồng được lập lịch chạy lại, hệ thống khôi phục trạng thái phù hợp để nó tiếp tục từ vị trí đã lưu.

### 7.1. Context switch không phải là một lệnh nhảy trong chương trình

**Chuyển ngữ cảnh (context switch)** xảy ra khi hệ thống tạm dừng một luồng/tiến trình và cho một luồng/tiến trình khác cơ hội sử dụng CPU. Hệ thống lưu trạng thái của ngữ cảnh đang rời CPU và khôi phục trạng thái của ngữ cảnh được chọn.

Một cách nhìn giản lược:

~~~text
CPU đang chạy luồng A
       |
       v
Lưu PC_A và trạng thái cần thiết
       |
       v
Khôi phục PC_B và trạng thái luồng B
       |
       v
CPU tiếp tục luồng B
~~~

Đây là hoạt động quản lý lập lịch và ngữ cảnh của hệ thống. Nó khác với lệnh nhảy do mã chương trình thực hiện: context switch không có nghĩa chương trình A chủ động chuyển sang một địa chỉ lệnh của chương trình B. Mỗi luồng vẫn giữ vị trí tiếp tục riêng.

### 7.2. Một tiến trình có thể có nhiều luồng đang chờ

Luồng có thể bị chặn vì chờ I/O, khóa, sự kiện hoặc thời gian. Trong lúc chờ, PC của nó vẫn là một phần trạng thái được duy trì. Khi điều kiện chờ được đáp ứng và hệ thống lập lịch lại, luồng tiếp tục theo cơ chế tương ứng.

## 8. Ngoại lệ, ngắt và sự kiện làm thay đổi luồng điều khiển

Không phải mọi thay đổi PC đều xuất phát từ nhánh trong mã thông thường. Một số sự kiện đặc biệt có thể chuyển điều khiển sang trình xử lý riêng.

### 8.1. Ngoại lệ đồng bộ

Ngoại lệ có thể phát sinh do thao tác đang thực hiện, chẳng hạn truy cập bộ nhớ không hợp lệ, lệnh không được hỗ trợ hoặc điều kiện lỗi được phát hiện bởi bộ xử lý hay runtime. Môi trường có thể chuyển tới trình xử lý ngoại lệ, báo lỗi cho ứng dụng hoặc kết thúc ngữ cảnh thực thi.

Tùy mô hình, hệ thống có thể lưu PC của lệnh gây lỗi, vị trí tiếp tục sau lệnh hoặc một trạng thái liên quan khác. Quy tắc này phụ thuộc kiến trúc và loại ngoại lệ. Không nên giả định mọi ngoại lệ đều quay lại tiếp tục từ cùng một vị trí.

### 8.2. Ngắt và sự kiện bất đồng bộ

Ngắt phần cứng hoặc sự kiện bất đồng bộ có thể làm CPU chuyển sang mã xử lý sự kiện. Sau khi xử lý, hệ thống có thể khôi phục ngữ cảnh trước đó hoặc chọn một ngữ cảnh khác để tiếp tục.

Ở mức ứng dụng, tín hiệu, callback hoặc sự kiện runtime có thể tạo ra chuyển tiếp điều khiển tương tự về mặt khái niệm, nhưng cơ chế cụ thể không nhất thiết là ngắt CPU. Cần phân biệt **sự kiện phần cứng/kiến trúc**, **ngoại lệ**, và **sự kiện do runtime hoặc ứng dụng quản lý**.

### 8.3. Điểm vào xử lý sự kiện và địa chỉ tiếp tục

Khi sự kiện xảy ra, hệ thống cần giữ đủ trạng thái để biết:

- Sự kiện được xử lý ở đâu.
- Ngữ cảnh nào đang bị tạm dừng.
- Có thể tiếp tục ngữ cảnh cũ hay cần kết thúc nó.
- Trạng thái nào phải được khôi phục trước khi tiếp tục.

Những chi tiết này thường do CPU, hệ điều hành, runtime hoặc cơ chế xử lý sự kiện của ứng dụng phối hợp. PC là một phần quan trọng nhưng không phải toàn bộ thông tin cần thiết.

## 9. CPU hiện đại: pipeline, dự đoán nhánh và thứ tự thực thi

Chu trình fetch-decode-execute giúp hiểu nguyên tắc, nhưng CPU hiện đại có thể thực hiện nhiều lệnh ở các giai đoạn khác nhau cùng lúc. Một số bộ xử lý còn thực hiện nội bộ theo thứ tự khác với thứ tự chương trình để tận dụng tài nguyên, sau đó bảo đảm kết quả kiến trúc phù hợp với ngữ nghĩa được quy định.

### 9.1. Pipeline

Trong pipeline, nhiều lệnh có thể đồng thời nằm ở các giai đoạn khác nhau:

~~~text
Chu kỳ:       1       2       3       4       5
Lệnh A:     FETCH   DECODE  EXECUTE WRITEBACK
Lệnh B:             FETCH   DECODE  EXECUTE WRITEBACK
Lệnh C:                     FETCH   DECODE  EXECUTE
~~~

Sơ đồ chỉ minh họa ý tưởng chồng lấp; số giai đoạn và độ trễ thực tế tùy CPU. Vì vậy, không nên hình dung PC luôn là một con trỏ vật lý đơn giản mà mọi khối phần cứng cùng sử dụng trong cùng một thời điểm.

### 9.2. Dự đoán nhánh

Một nhánh có điều kiện có thể làm thay đổi luồng lệnh tiếp theo. Để giảm thời gian chờ, CPU có thể **dự đoán** nhánh sẽ đi theo hướng nào và lấy lệnh từ đường dự đoán trước khi biết kết quả cuối.

Nếu dự đoán sai, những thao tác suy đoán không được phép làm thay đổi trạng thái kiến trúc như thể chúng đã hoàn tất bình thường; bộ xử lý loại bỏ hoặc khôi phục phần thực thi suy đoán theo cơ chế của nó rồi tiếp tục đường đúng.

Điều này cho thấy **địa chỉ lệnh đang được xử lý nội bộ** và **PC kiến trúc được chương trình quan sát theo quy tắc** có thể không trùng nhau ở mọi thời điểm. Khi nói về PC trong bài học cơ bản, ta chủ yếu nói tới trạng thái kiến trúc hoặc vị trí tiếp tục theo mô hình thực thi.

### 9.3. Thực hiện ngoài thứ tự

Một CPU có thể thực hiện một số thao tác độc lập theo thứ tự nội bộ khác với thứ tự chương trình, nhưng vẫn bảo đảm kết quả kiến trúc quan sát được phù hợp với quy tắc. Cách này không có nghĩa chương trình tùy ý thay đổi thứ tự logic; nó là kỹ thuật triển khai bộ xử lý.

Khi có ngoại lệ hoặc ngắt cần được trình bày như xảy ra tại một điểm xác định, CPU cần cơ chế duy trì trạng thái chính xác (precise state) theo kiến trúc. Nhờ đó, phần mềm có thể xử lý lỗi và tiếp tục hoặc kết thúc theo quy tắc.

## 10. Ví dụ tổng hợp: theo dõi PC qua một đoạn lệnh

Giả sử một máy thực thi giả định dùng chỉ số lệnh thay vì địa chỉ byte. Chương trình kiểm tra một giá trị, chọn một trong hai nhánh, rồi kết thúc:

~~~text
Chỉ số  Lệnh
   0    LOAD value
   1    COMPARE value, 0
   2    JUMP_IF_ZERO 6
   3    CALL handleNonZero
   4    JUMP 7
   5    UNUSED
   6    CALL handleZero
   7    RETURN
~~~

### 10.1. Trường hợp value khác 0

| Bước | PC trước khi thực hiện | Lệnh | Kết quả vị trí tiếp theo |
| --- | ---: | --- | ---: |
| 1 | 0 | LOAD value | 1 |
| 2 | 1 | COMPARE value, 0 | 2 |
| 3 | 2 | JUMP_IF_ZERO 6 | 3 vì điều kiện sai |
| 4 | 3 | CALL handleNonZero | Chuyển tới phần bắt đầu của handleNonZero; lưu vị trí quay về |
| 5 | Trong thủ tục | RETURN | Quay lại vị trí tiếp tục sau CALL |
| 6 | 4 | JUMP 7 | 7 |
| 7 | 7 | RETURN | Kết thúc đoạn thực thi hiện tại |

### 10.2. Trường hợp value bằng 0

Ở bước 3, điều kiện đúng nên PC chuyển tới 6. Máy thực thi gọi handleZero rồi quay lại vị trí tiếp tục sau lời gọi. Lệnh tại 3 và 4 không được thực hiện trên nhánh này.

Điểm cần ghi nhớ: PC không nhất thiết chỉ tăng theo từng lệnh. Nó có thể:

- Tiến tuần tự khi không có chuyển điều khiển.
- Chuyển tới đích nhảy khi điều kiện hoặc lệnh yêu cầu.
- Chuyển tới phần được gọi và lưu vị trí quay về.
- Khôi phục vị trí tiếp tục khi trả về.
- Chuyển sang trình xử lý sự kiện hoặc ngoại lệ theo cơ chế nền tảng.

## 11. PC và công cụ gỡ lỗi

Debugger thường cho phép tạm dừng chương trình và quan sát vị trí thực thi. Với mã native, nó có thể hiển thị địa chỉ lệnh, tên hàm hoặc dòng mã nguồn tương ứng. Với máy ảo, debugger có thể hiển thị vị trí bytecode, frame và trạng thái của bộ máy thực thi.

### 11.1. Breakpoint và single-step

- **Breakpoint:** yêu cầu môi trường tạm dừng khi thực thi tới một vị trí hoặc điều kiện xác định.
- **Single-step:** cho phép tiếp tục từng lệnh hoặc từng bước ở mức trừu tượng mà debugger hỗ trợ.
- **Backtrace/call stack:** hiển thị chuỗi lời gọi đang hoạt động, giúp hiểu cách ngữ cảnh đến vị trí hiện tại.

Các tính năng này giúp quan sát PC và trạng thái liên quan, nhưng bước mà debugger gọi là “một lệnh” có thể là một lệnh máy, một bytecode hoặc một dòng/biểu thức mức nguồn tùy chế độ.

### 11.2. Vì sao dòng mã hiển thị có thể không khớp từng lệnh?

Tối ưu hóa có thể:

- Gộp nhiều thao tác nguồn thành một đoạn mã.
- Nội tuyến lời gọi hàm.
- Loại bỏ mã không ảnh hưởng kết quả.
- Sắp xếp lại các thao tác độc lập.
- Tạo mã máy động không có dòng nguồn tương ứng trực tiếp.

Do đó, debugger có thể hiển thị dòng nguồn lặp lại, nhảy qua dòng hoặc ánh xạ một địa chỉ tới nhiều vị trí nguồn tùy metadata. Điều đó không nhất thiết có nghĩa PC bị sai; có thể là hệ quả của việc mã đã được biến đổi khi xây dựng hoặc khi chạy.

## 12. Các nhầm lẫn phổ biến

**Nhầm lẫn 1 — “PC là số dòng mã nguồn hiện tại.”**  
PC thường là địa chỉ hoặc chỉ số trong biểu diễn thực thi. Dòng nguồn chỉ là vị trí được ánh xạ từ thông tin gỡ lỗi hoặc metadata.

**Nhầm lẫn 2 — “PC luôn tăng một đơn vị sau mỗi lệnh.”**  
Độ dài lệnh có thể khác nhau; nhảy, gọi, trả về và ngoại lệ còn thay đổi vị trí tiếp theo.

**Nhầm lẫn 3 — “PC là toàn bộ trạng thái của chương trình.”**  
Để tiếp tục đúng còn cần thanh ghi, stack, trạng thái bộ nhớ và thông tin ngữ cảnh khác.

**Nhầm lẫn 4 — “Một tiến trình chỉ có một PC.”**  
Một tiến trình đa luồng có nhiều luồng, mỗi luồng duy trì trạng thái thực thi riêng, bao gồm PC hoặc trạng thái tương đương.

**Nhầm lẫn 5 — “Context switch là một lệnh nhảy sang chương trình khác.”**  
Đó là thao tác lưu và khôi phục trạng thái thực thi do hệ thống lập lịch quản lý. Mỗi ngữ cảnh tiếp tục từ trạng thái riêng của nó.

**Nhầm lẫn 6 — “PC của máy ảo và PC của CPU là một.”**  
Máy ảo chạy trên CPU vật lý có thể duy trì vị trí bytecode riêng, trong khi CPU có PC cho mã máy đang thực thi bộ máy ảo hoặc mã đã biên dịch.

**Nhầm lẫn 7 — “CPU hiện đại luôn thực hiện đúng từng lệnh theo thứ tự đơn giản trong sơ đồ.”**  
Pipeline, dự đoán nhánh và thực hiện ngoài thứ tự làm thay đổi cách triển khai nội bộ, nhưng bộ xử lý phải bảo toàn ngữ nghĩa kiến trúc mà phần mềm dựa vào.

**Nhầm lẫn 8 — “Một lệnh ngoại lệ luôn quay lại đúng lệnh kế tiếp.”**  
Vị trí tiếp tục phụ thuộc loại ngoại lệ, kiến trúc và chính sách xử lý. Một số lỗi khiến tiến trình kết thúc thay vì tiếp tục.

## 13. Tự kiểm tra kiến thức

### Tình huống A: lệnh nhảy

PC đang trỏ tới một lệnh nhảy vô điều kiện có đích là vị trí 800. Sau khi lệnh được thực hiện, vị trí tiếp theo có nhất thiết là địa chỉ ngay sau lệnh nhảy không?

**Gợi ý:** không. Luồng điều khiển chuyển tới đích nhảy nếu lệnh được thực hiện bình thường.

### Tình huống B: lời gọi lồng nhau

Đoạn chính gọi A, A gọi B, rồi B trả về. Hệ thống cần giữ thông tin gì để tiếp tục đúng?

**Gợi ý:** cần duy trì các vị trí quay về tương ứng với từng lần gọi và các trạng thái frame/ngữ cảnh liên quan. Khi B trả về, thực thi tiếp trong A; khi A trả về, thực thi tiếp trong đoạn chính.

### Tình huống C: hai luồng trong một tiến trình

Luồng A đang chờ I/O, luồng B tiếp tục xử lý. Có thể nói PC của tiến trình đã chuyển từ vị trí A sang vị trí B không?

**Gợi ý:** nên nói hệ thống đã chuyển CPU từ ngữ cảnh luồng A sang luồng B. Mỗi luồng có PC và trạng thái riêng; vị trí của A vẫn được giữ để tiếp tục sau này.

### Tình huống D: máy ảo

Debugger hiển thị bytecode đang ở chỉ số 20, nhưng CPU đang thực thi một địa chỉ mã máy khác. Hai thông tin này có mâu thuẫn không?

**Gợi ý:** không. Chúng thuộc hai tầng thực thi: vị trí bytecode của chương trình khách và PC của CPU cho mã máy của máy ảo hoặc mã native đã biên dịch.

## 14. Ghi nhớ cốt lõi

**Bộ đếm lệnh** là trạng thái xác định vị trí tiếp theo trong một luồng thực thi. Ở mức khái niệm, môi trường lấy lệnh, giải mã, thực hiện và cập nhật trạng thái; vị trí tiếp theo có thể tuần tự hoặc chuyển sang đích khác tùy lệnh và sự kiện.

- Lệnh tuần tự thường tiếp tục ở vị trí kế tiếp theo định dạng.
- Lệnh nhảy có thể chuyển PC tới đích; nhánh có điều kiện phụ thuộc trạng thái điều kiện.
- Lời gọi cần lưu thông tin quay về; trả về khôi phục vị trí tiếp tục.
- Ngoại lệ, ngắt và sự kiện có thể chuyển điều khiển sang trình xử lý khác.
- Mỗi luồng thực thi duy trì PC hoặc trạng thái tương đương riêng; context switch lưu và khôi phục các trạng thái đó.
- CPU, máy ảo và bộ thông dịch có thể duy trì các vị trí lệnh ở những tầng khác nhau.
- CPU hiện đại có thể pipeline, dự đoán nhánh và thực hiện ngoài thứ tự nhưng vẫn phải bảo toàn ngữ nghĩa kiến trúc.

Hiểu PC giúp giải thích cách chương trình tiến qua các lệnh, cách điều khiển chuyển nhánh và cách hệ thống tiếp tục một ngữ cảnh sau khi tạm dừng. Đây là khái niệm nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
