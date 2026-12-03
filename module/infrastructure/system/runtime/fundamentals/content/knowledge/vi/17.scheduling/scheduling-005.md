# Ưu tiên, công bằng và nguy cơ bỏ đói

## 1. Vì sao bộ lập lịch cần cân bằng ưu tiên và công bằng?

Một hệ thống thường có nhiều luồng, tiến trình hoặc tác vụ cùng muốn sử dụng CPU. Tại một thời điểm, số đơn vị thực thi sẵn sàng chạy có thể lớn hơn số CPU logic có thể phục vụ đồng thời. Bộ lập lịch phải quyết định công việc nào được chạy trước, công việc nào cần chờ và mỗi công việc nhận được bao nhiêu thời gian xử lý.

**Ưu tiên (priority)** thể hiện mức quan trọng tương đối của một đơn vị thực thi theo chính sách hệ thống. **Công bằng (fairness)** nói về cách chia cơ hội hoặc tài nguyên giữa các đơn vị đủ điều kiện. **Bỏ đói (starvation)** xảy ra khi một đơn vị liên tục không nhận được tài nguyên cần thiết trong thời gian dài vì các đơn vị khác luôn được phục vụ trước.

Ba khái niệm này có quan hệ chặt chẽ nhưng không đồng nghĩa. Một chính sách ưu tiên nghiêm ngặt có thể phục vụ rất tốt tác vụ quan trọng nhưng làm tác vụ ưu tiên thấp bị bỏ đói. Một chính sách chia CPU công bằng có thể tăng khả năng tiến triển của mọi tác vụ nhưng không đáp ứng được thời hạn nghiêm ngặt của một luồng điều khiển thời gian thực.

Bài thuộc chương **Lập lịch** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Lập lịch có thể do hệ điều hành, hypervisor, runtime, bộ điều khiển tác vụ hoặc RTOS thực hiện; tên mức ưu tiên và chính sách cụ thể phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Giải thích priority, fairness và starvation.
- Phân biệt ưu tiên tĩnh, ưu tiên động, preemptive và cooperative scheduling.
- Hiểu các tiêu chí đo công bằng và chất lượng lập lịch.
- Nhận diện starvation và các cách giảm nguy cơ như aging.
- Phân tích priority inversion và các cơ chế inheritance/ceiling.
- Phân biệt mục tiêu lập lịch thông thường với yêu cầu thời gian thực.
- Hiểu ảnh hưởng của đa lõi, affinity, nhóm tài nguyên và giới hạn CPU.

## 2. Đơn vị được lập lịch và trạng thái sẵn sàng

Đơn vị mà bộ lập lịch lựa chọn có thể là thread, process, task, fiber hoặc một đơn vị thực thi do runtime quản lý. Không phải hệ thống nào cũng lập lịch trực tiếp cùng một loại đối tượng:

- Hệ điều hành có thể lập lịch thread kernel.
- Runtime có thể lập lịch coroutine hoặc tác vụ nhẹ trên một tập worker thread.
- RTOS có thể lập lịch task theo mức ưu tiên và trạng thái chờ.
- Hypervisor có thể chia CPU cho máy ảo hoặc virtual CPU, bên trong guest OS lại có bộ lập lịch riêng.

Một đơn vị chỉ cạnh tranh CPU khi nó **runnable/ready**. Đơn vị đang blocked chờ I/O, khóa hoặc sự kiện thường không nằm trong hàng đợi chạy cho đến khi điều kiện chờ được đáp ứng. Vì vậy, khi nói một tác vụ được phục vụ công bằng, cần xác định nó có thực sự sẵn sàng chạy trong khoảng thời gian đang đo hay không.

~~~mermaid
stateDiagram-v2
    [*] --> Ready: đủ điều kiện chạy
    Ready --> Running: scheduler chọn
    Running --> Ready: preempt / nhường CPU
    Running --> Waiting: chờ I/O / lock / event
    Waiting --> Ready: điều kiện chờ hoàn tất
    Running --> Finished: hoàn thành
    Finished --> [*]
~~~

Một tác vụ chờ mạng trong 5 giây không nhất thiết bị scheduler đối xử bất công nếu trong thời gian đó nó không runnable. Ngược lại, một tác vụ luôn runnable nhưng không được cấp CPU trong thời gian dài là dấu hiệu cần điều tra.

## 3. Priority là gì?

Priority là thuộc tính hoặc giá trị được chính sách lập lịch dùng để quyết định thứ tự phục vụ. Hệ thống có thể biểu diễn ưu tiên bằng số, nhóm, lớp hoặc chính sách riêng. Không có quy ước số chung cho mọi nền tảng: có hệ thống số nhỏ hơn nghĩa là ưu tiên cao hơn, hệ thống khác dùng số lớn hơn.

Priority có thể áp dụng ở nhiều cấp:

- Mức ưu tiên của thread hoặc task.
- Lớp lập lịch của tiến trình.
- Trọng số CPU của nhóm hoặc container.
- Mức ưu tiên của ngắt hoặc tác vụ thời gian thực.
- Mức ưu tiên của yêu cầu trong hàng đợi ứng dụng.

Một tác vụ ưu tiên cao thường được chọn trước tác vụ ưu tiên thấp khi cả hai đều runnable và chính sách cho phép. Nhưng ưu tiên cao không có nghĩa nó luôn chạy ngay: nó vẫn có thể bị chặn bởi lock, I/O, CPU quota, affinity, giới hạn nhóm hoặc tác vụ có ưu tiên cao hơn.

### 3.1. Priority không phải mức độ quan trọng nghiệp vụ duy nhất

Một tác vụ quan trọng với người dùng không nhất thiết phải có mức ưu tiên CPU cao nhất. Nếu mọi thao tác đều được gắn mức cao, thứ bậc ưu tiên mất ý nghĩa và tác vụ nền có thể bị bỏ đói.

Khi thiết kế, cần xác định tác vụ nào thực sự cần phản hồi nhanh, tác vụ nào cần thông lượng ổn định, tác vụ nào có deadline và tác vụ nào có thể chờ. Priority nên phản ánh yêu cầu vận hành cụ thể, không chỉ cảm giác “quan trọng”.

## 4. Ưu tiên tĩnh và ưu tiên động

### 4.1. Ưu tiên tĩnh (static priority)

Ưu tiên tĩnh được gán trước hoặc thay đổi rất ít trong quá trình thực thi. Ví dụ, tác vụ điều khiển quan trọng có thể luôn ở mức cao hơn tác vụ ghi log.

Ưu điểm:

- Dễ phân tích và dự đoán hơn khi tập tác vụ và thời gian thực thi đã biết.
- Có thể phù hợp với hệ thống nhúng/thời gian thực có phân lớp rõ.
- Hành vi tương đối ổn định và dễ giải thích.

Đánh đổi:

- Tác vụ ưu tiên thấp có thể chờ rất lâu nếu tải ưu tiên cao liên tục.
- Một mức ưu tiên gán sai có thể ảnh hưởng toàn hệ thống.
- Khó thích ứng khi đặc tính tải thay đổi.

### 4.2. Ưu tiên động (dynamic priority)

Ưu tiên động có thể thay đổi theo thời gian hoặc trạng thái. Scheduler có thể điều chỉnh dựa trên thời gian chờ, mức sử dụng CPU gần đây, tương tác, deadline hoặc chính sách nhóm.

Ví dụ, một tác vụ đã chờ lâu có thể được tăng ưu tiên tạm thời; một tác vụ vừa dùng nhiều CPU có thể được điều chỉnh để nhường cơ hội cho tác vụ khác. Một số hệ thống dùng nhiều lớp ưu tiên và cơ chế boost/decay.

Ưu điểm là thích ứng tốt hơn với tải thay đổi và có thể giảm starvation. Đổi lại, hành vi khó dự đoán hơn nếu chính sách điều chỉnh phức tạp; cần tránh dao động ưu tiên hoặc thao túng mức ưu tiên.

| Tiêu chí | Ưu tiên tĩnh | Ưu tiên động |
| --- | --- | --- |
| Cách gán | Cố định hoặc ít đổi. | Điều chỉnh theo trạng thái/chính sách. |
| Dễ phân tích | Thường dễ hơn khi tải biết trước. | Cần phân tích quy tắc điều chỉnh. |
| Khả năng thích ứng | Hạn chế hơn. | Có thể thích ứng với tải và thời gian chờ. |
| Starvation | Có thể xảy ra nếu ưu tiên cao luôn bận. | Có thể giảm bằng aging/boost nhưng không tự động được bảo đảm. |

## 5. Preemptive và cooperative scheduling

Ưu tiên quyết định tương quan giữa các tác vụ; preemption quyết định scheduler có thể lấy CPU khỏi tác vụ đang chạy hay không.

### 5.1. Preemptive scheduling

Trong **preemptive scheduling**, hệ thống có thể tạm dừng một tác vụ đang chạy để chuyển CPU sang tác vụ khác. Việc này có thể xảy ra khi hết quantum, xuất hiện tác vụ ưu tiên cao hơn hoặc có sự kiện lập lịch theo chính sách.

Ưu điểm:

- Tác vụ có yêu cầu phản hồi cao có thể được chạy sớm hơn.
- Một tác vụ không hợp tác hoặc chạy lâu không nhất thiết giữ CPU vô hạn.
- Có thể chia CPU theo lát thời gian và chính sách ưu tiên.

Đánh đổi:

- Tăng số lần chuyển ngữ cảnh và chi phí điều phối.
- Mã đồng thời phải xử lý việc bị tạm dừng ở nhiều điểm.
- Có thể làm tăng tranh chấp khóa hoặc priority inversion.

### 5.2. Cooperative scheduling

Trong **cooperative scheduling**, tác vụ thường tiếp tục chạy cho đến khi tự nhường quyền, chờ một sự kiện hoặc kết thúc. Runtime có thể chuyển sang tác vụ khác khi tác vụ hiện tại yield hoặc await một thao tác không chặn.

Ưu điểm là điểm chuyển đổi có thể dễ kiểm soát hơn trong một số runtime và chi phí điều phối có thể thấp. Nhược điểm là một tác vụ không nhường quyền có thể làm chậm tất cả tác vụ khác trên cùng worker.

### 5.3. Ưu tiên và preemption là hai trục khác nhau

Một scheduler có thể dùng ưu tiên nhưng chỉ chuyển tác vụ tại điểm yield; scheduler khác có thể preempt theo quantum và chọn tác vụ theo fairness/weight thay vì mức ưu tiên nghiêm ngặt.

Không nên đồng nhất “priority cao” với “preemptive”, hoặc “cooperative” với “không có ưu tiên”. Đây là các lựa chọn thiết kế khác nhau.

## 6. Công bằng (fairness) trong lập lịch

Fairness là cách phân phối cơ hội sử dụng CPU giữa các tác vụ đủ điều kiện. “Công bằng” không nhất thiết có nghĩa mỗi tác vụ nhận đúng cùng số chu kỳ CPU. Tác vụ có trọng số, deadline hoặc nhu cầu khác nhau có thể được phân bổ khác nhau theo chính sách.

Một số cách hiểu:

- **Equal-share fairness:** các đơn vị cùng nhóm/điều kiện nhận phần CPU gần bằng nhau.
- **Weighted fairness:** đơn vị có trọng số cao nhận phần CPU lớn hơn theo tỷ lệ chính sách.
- **Proportional fairness:** phân bổ cân bằng giữa lợi ích của từng đơn vị và mức chia sẻ tổng thể.
- **Fairness theo nhóm:** bảo đảm một nhóm tiến trình hoặc tenant nhận phần tài nguyên được cấp, rồi chia tiếp bên trong nhóm.

### 6.1. Ví dụ chia CPU theo trọng số

Giả sử một CPU có 100 đơn vị thời gian để chia cho ba nhóm runnable có trọng số 1, 2 và 1. Nếu chính sách weighted share phân bổ đúng tỷ lệ trong cùng khoảng quan sát, phần chia mục tiêu là:

| Nhóm | Trọng số | Tỷ lệ mục tiêu | CPU trong 100 đơn vị |
| --- | ---: | ---: | ---: |
| A | 1 | 25% | 25 |
| B | 2 | 50% | 50 |
| C | 1 | 25% | 25 |

Đây là ví dụ lý tưởng hóa. Scheduler thực tế có thể chia theo lát nhỏ, điều chỉnh theo thời gian runnable, quota, affinity, mức tải và các ràng buộc khác. Tỷ lệ không có nghĩa mọi cửa sổ thời gian ngắn đều chính xác tuyệt đối.

### 6.2. Công bằng giữa tác vụ và công bằng giữa nhóm

Nếu một ứng dụng tạo 100 thread còn ứng dụng khác chỉ tạo 1 thread, chính sách chia công bằng theo thread có thể khiến ứng dụng tạo nhiều thread nhận phần CPU lớn hơn. Một hệ thống muốn công bằng giữa ứng dụng có thể chia CPU theo process, user, cgroup, container hoặc nhóm rồi mới chia bên trong.

Do đó, cần xác định đơn vị công bằng: thread, process, người dùng, dịch vụ, container hay tenant. Chọn sai đơn vị có thể tạo động cơ tăng số luồng để giành thêm CPU.

## 7. Đo công bằng và chất lượng lập lịch

Không có một chỉ số duy nhất mô tả mọi khía cạnh. Một scheduler có thể công bằng về CPU share nhưng vẫn tạo độ trễ phản hồi cao cho một số tác vụ.

| Chỉ số | Ý nghĩa |
| --- | --- |
| **CPU share** | Phần thời gian CPU mỗi tác vụ/nhóm nhận được khi runnable. |
| **Waiting time** | Thời gian đơn vị thực thi ở trạng thái sẵn sàng nhưng chưa được chạy. |
| **Response time** | Thời gian từ lúc yêu cầu đến khi bắt đầu có phản hồi. |
| **Turnaround time** | Thời gian từ khi công việc được nhận đến khi hoàn tất. |
| **Throughput** | Số công việc hoàn tất trong một đơn vị thời gian. |
| **Deadline miss** | Số hoặc tỷ lệ công việc không hoàn thành trước hạn. |
| **Jitter** | Mức dao động thời gian đáp ứng hoặc thời điểm thực thi. |
| **Maximum wait** | Thời gian chờ lớn nhất của đơn vị runnable trong cửa sổ quan sát. |

Một phép đo công bằng cần xác định khoảng thời gian, tải đầu vào, số CPU được phép dùng và trạng thái runnable. Nếu tác vụ blocked phần lớn thời gian, CPU share thấp không tự chứng minh nó bị bỏ đói.

### 7.1. Chỉ số Jain's fairness index

Trong một số phân tích phân bổ tài nguyên, có thể dùng chỉ số công bằng Jain:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_{i=1}^{n}x_i)^2}{n\sum_{i=1}^{n}x_i^2}
\]

Trong đó xᵢ là lượng tài nguyên mà đơn vị i nhận được trong cùng khoảng đo, với điều kiện các giá trị và tập đơn vị được chọn phù hợp. Chỉ số nằm trong khoảng từ 1/n đến 1 khi các xᵢ không âm và không phải tất cả đều bằng 0. Giá trị gần 1 biểu thị phân phối đồng đều hơn theo cách đo này.

Chỉ số này không biết trọng số mong muốn, deadline hay nhu cầu khác nhau của các tác vụ. Vì vậy, không nên dùng nó một mình để đánh giá scheduler có đáp ứng yêu cầu hệ thống hay không.

## 8. Starvation: tác vụ bị bỏ đói

**Starvation** xảy ra khi một đơn vị runnable liên tục không nhận đủ tài nguyên để tiến triển vì chính sách hoặc tranh chấp khiến đơn vị khác luôn được phục vụ trước.

Ví dụ, scheduler dùng strict priority. Một tác vụ mức thấp luôn sẵn sàng chạy, nhưng liên tục có tác vụ mức cao hơn đến và chiếm CPU. Nếu tải ưu tiên cao không giảm, tác vụ thấp có thể chờ vô hạn.

~~~mermaid
flowchart TD
    A["Tác vụ ưu tiên thấp đang runnable"]
    B["Tác vụ ưu tiên cao liên tục xuất hiện"]
    C["Scheduler luôn chọn tác vụ ưu tiên cao"]
    D["Tác vụ thấp tiếp tục chờ"]
    E["Thời gian chờ kéo dài / starvation"]
    A --> B --> C --> D --> E
    D --> B
~~~

Starvation không chỉ xảy ra ở CPU:

- Luồng liên tục không lấy được mutex vì luồng khác được cấp lock trước.
- Yêu cầu trong queue bị các yêu cầu ưu tiên cao vượt qua liên tục.
- Tenant có trọng số thấp bị giới hạn tài nguyên bởi nhóm khác.
- Tác vụ nền không nhận đủ băng thông I/O hoặc slot pool.

### 8.1. Starvation khác deadlock

| Đặc điểm | Starvation | Deadlock |
| --- | --- | --- |
| Tiến triển hệ thống | Một số tác vụ khác vẫn có thể tiến triển. | Một nhóm tác vụ bị kẹt do phụ thuộc vòng hoặc điều kiện chờ không thể giải quyết. |
| Nguyên nhân | Chính sách ưu tiên/phân bổ hoặc cạnh tranh kéo dài. | Chuỗi chờ tài nguyên tạo vòng phụ thuộc hoặc trạng thái không thể tiếp tục. |
| Khả năng tự hết | Có thể hết khi tải hoặc thứ tự phục vụ thay đổi. | Thường cần thay đổi trạng thái, hủy tác vụ hoặc can thiệp. |
| Ví dụ | Tác vụ thấp luôn bị tác vụ cao vượt qua. | A giữ khóa 1 chờ khóa 2, B giữ khóa 2 chờ khóa 1. |

Một hệ thống có thể không deadlock nhưng vẫn không đáp ứng vì một tác vụ quan trọng bị starvation.

## 9. Aging: tăng ưu tiên theo thời gian chờ

**Aging** là kỹ thuật điều chỉnh ưu tiên dựa trên thời gian chờ. Tác vụ chờ càng lâu có thể được tăng ưu tiên dần để cuối cùng có cơ hội vượt qua những tác vụ mới hơn hoặc ít chờ hơn.

Ví dụ khái niệm:

~~~text
effective_priority =
    base_priority + aging_bonus(wait_time)

aging_bonus tăng khi wait_time tăng,
theo giới hạn và quy tắc của scheduler.
~~~

Nếu hệ thống quy ước số lớn hơn là ưu tiên cao, công thức trên có thể phù hợp; nếu quy ước ngược lại, cách tính phải đảo tương ứng.

Ưu điểm:

- Giảm nguy cơ tác vụ ưu tiên thấp chờ vô hạn.
- Cải thiện maximum wait trong một số chính sách.
- Cho phép ưu tiên cao vẫn được phục vụ trước trong ngắn hạn, nhưng tác vụ chờ lâu dần được nâng lên.

Đánh đổi:

- Tác vụ chờ lâu có thể làm thay đổi thứ tự phục vụ dự kiến.
- Cần giới hạn mức tăng và xử lý tác vụ liên tục bị block/runnable.
- Aging không giải quyết được mọi trường hợp, chẳng hạn tài nguyên bị giữ vô hạn hoặc tác vụ không thể chạy do deadlock.

## 10. Fair queueing, round-robin và weighted round-robin

Một số chính sách chia CPU bằng cách cấp lát thời gian cho các đơn vị theo vòng hoặc theo trọng số.

### 10.1. Round-robin

Round-robin đưa các đơn vị runnable vào hàng đợi và lần lượt cấp mỗi đơn vị một quantum. Khi hết quantum, tác vụ bị đưa về cuối hàng nếu vẫn runnable.

Ưu điểm là dễ hiểu và có thể giới hạn thời gian chờ tương đối khi số đơn vị và quantum hữu hạn. Đánh đổi là quantum quá nhỏ làm tăng context switch; quantum quá lớn làm tăng response time cho tác vụ mới đến.

### 10.2. Weighted round-robin

Weighted round-robin cấp số lượt hoặc lượng thời gian tỷ lệ với trọng số. Nhóm có trọng số 2 có thể nhận khoảng gấp đôi lượt hoặc CPU so với nhóm trọng số 1 trong chu kỳ phù hợp.

### 10.3. Fair queueing và virtual runtime

Một số scheduler theo dõi lượng CPU đã nhận, trọng số và thời gian chạy ảo để chọn đơn vị đang được phục vụ ít hơn so với phần chia mục tiêu. Ý tưởng là giữ sai lệch phân bổ ở mức nhỏ theo thời gian, thay vì chỉ chọn theo một mức ưu tiên cứng.

Những thuật toán cụ thể khác nhau giữa hệ điều hành và runtime. Tên gọi như fair scheduler không có nghĩa mọi thread luôn nhận bằng nhau; fairness thường được xác định theo trọng số và phạm vi nhóm.

## 11. Priority inversion: ưu tiên cao phải chờ ưu tiên thấp

**Priority inversion** xảy ra khi tác vụ ưu tiên cao bị chặn bởi tài nguyên do tác vụ ưu tiên thấp đang giữ. Trong một số tình huống, tác vụ ưu tiên trung bình có thể chiếm CPU, khiến tác vụ thấp không chạy để nhả tài nguyên; kết quả là tác vụ cao tiếp tục chờ.

Ví dụ:

1. Tác vụ L (ưu tiên thấp) lấy mutex M.
2. Tác vụ H (ưu tiên cao) cần M nên bị block.
3. Tác vụ M (ưu tiên trung bình) trở nên runnable và chiếm CPU.
4. L không được chạy để nhả M.
5. H tiếp tục bị chặn dù ưu tiên cao nhất trong ba tác vụ.

~~~mermaid
sequenceDiagram
    participant L as Tác vụ L (thấp)
    participant M as Tác vụ M (trung bình)
    participant H as Tác vụ H (cao)
    L->>L: Khóa mutex M
    H->>L: Cần mutex, bị chặn
    M->>M: Được scheduler cấp CPU
    Note over L,H: L không chạy để nhả khóa; H phải chờ
    M->>M: Hoàn tất phần việc
    L->>L: Chạy tiếp và nhả mutex
    L-->>H: Mutex sẵn sàng
    H->>H: Tiếp tục công việc
~~~

Priority inversion không nhất thiết là bug trong thao tác mutex; nó là hệ quả của cách phối hợp priority với tài nguyên đồng bộ. Trong hệ thống có deadline, thời gian chờ khóa có thể làm trễ tác vụ quan trọng.

## 12. Priority inheritance

**Priority inheritance** là cơ chế tạm thời nâng ưu tiên của tác vụ đang giữ mutex lên mức cần thiết để phục vụ tác vụ ưu tiên cao đang chờ mutex đó. Khi nhả khóa, tác vụ giữ khóa có thể trở lại mức ưu tiên ban đầu hoặc mức được tính theo những khóa khác mà nó còn giữ.

Với ví dụ L/H/M:

1. L giữ mutex.
2. H ưu tiên cao bị chặn vì cần mutex.
3. Hệ thống tạm nâng ưu tiên của L lên mức của H.
4. L được chọn chạy trước M, hoàn tất vùng tới hạn và nhả mutex.
5. H nhận mutex và tiếp tục.
6. L trở về mức ưu tiên thích hợp sau khi không còn cần inheritance.

~~~mermaid
flowchart TD
    A["L giữ mutex"]
    B["H ưu tiên cao chờ mutex"]
    C["L kế thừa ưu tiên của H"]
    D["L được chạy để hoàn tất vùng tới hạn"]
    E["L nhả mutex"]
    F["H tiếp tục"]
    G["L trở về mức ưu tiên phù hợp"]
    A --> B --> C --> D --> E --> F
    E --> G
~~~

Priority inheritance giúp giảm một số dạng inversion nhưng không tự loại bỏ deadlock, thời gian giữ khóa dài hoặc mọi nguồn chờ khác. Nếu một tác vụ giữ nhiều mutex, quy tắc kế thừa có thể phức tạp và phụ thuộc RTOS/OS.

## 13. Priority ceiling

**Priority ceiling protocol** gán một mức trần ưu tiên cho tài nguyên hoặc mutex dựa trên tập tác vụ có thể sử dụng nó. Khi một tác vụ khóa tài nguyên, hệ thống có thể nâng ưu tiên của nó tới ceiling theo quy tắc giao thức.

Mục tiêu là hạn chế priority inversion và trong một số mô hình thời gian thực có thể hỗ trợ phân tích chặn (blocking) có giới hạn. Có nhiều biến thể ceiling protocol; quy tắc khóa, nâng ưu tiên và điều kiện chặn không giống nhau trên mọi RTOS.

Priority ceiling cần biết hoặc ước lượng tập tác vụ dùng tài nguyên và mức ưu tiên của chúng. Cấu hình sai có thể làm tác vụ nhận mức ưu tiên không phù hợp hoặc gây chặn không cần thiết.

### 13.1. Inheritance và ceiling khác nhau thế nào?

| Cơ chế | Cách hoạt động | Điểm cần lưu ý |
| --- | --- | --- |
| Priority inheritance | Tác vụ giữ khóa được nâng theo ưu tiên của tác vụ đang chờ. | Mức nâng phụ thuộc waiter và chuỗi khóa. |
| Priority ceiling | Tài nguyên có ceiling; tác vụ khóa có thể được nâng theo mức trần đã cấu hình. | Cần cấu hình ceiling đúng theo tập tác vụ có thể sử dụng tài nguyên. |

Hai cơ chế đều nhằm kiểm soát inversion trong bối cảnh khóa, nhưng semantics cụ thể phải theo tài liệu nền tảng.

## 14. Ưu tiên và hệ thống thời gian thực

Trong hệ thống thời gian thực, kết quả đúng cần xuất hiện trong giới hạn thời gian. Một tác vụ điều khiển có thể phải hoàn tất trước deadline; chạy đúng nhưng quá muộn vẫn là thất bại.

Các khái niệm:

- **Deadline:** thời điểm muộn nhất mà công việc cần hoàn thành.
- **Period:** khoảng lặp giữa các lần kích hoạt của tác vụ tuần hoàn.
- **Execution time:** thời gian CPU cần thiết để hoàn tất một lần thực thi, thường được phân tích theo WCET (worst-case execution time).
- **Release time:** thời điểm tác vụ trở nên sẵn sàng thực thi.
- **Response time:** thời gian từ khi tác vụ được kích hoạt đến khi hoàn tất.
- **Jitter:** độ dao động của thời điểm kích hoạt hoặc đáp ứng.

Ưu tiên cao có thể giúp tác vụ deadline quan trọng được chạy sớm, nhưng chỉ đặt priority cao không chứng minh hệ thống đáp ứng deadline. Cần phân tích tổng tải, thời gian thực thi xấu nhất, thời gian chặn do khóa, ngắt và các tác vụ ưu tiên cao hơn.

### 14.1. Hard, firm và soft real-time

| Loại | Ý nghĩa khái quát |
| --- | --- |
| **Hard real-time** | Bỏ lỡ deadline được xem là thất bại nghiêm trọng theo yêu cầu hệ thống. |
| **Firm real-time** | Kết quả sau deadline không còn giá trị, dù bỏ lỡ có thể không gây hậu quả thảm khốc. |
| **Soft real-time** | Deadline quan trọng nhưng bỏ lỡ đôi khi vẫn chấp nhận được; chất lượng dịch vụ suy giảm. |

Một hệ thống multimedia có thể chấp nhận một số frame đến trễ; một bộ điều khiển an toàn có thể không chấp nhận deadline miss. Chính sách ưu tiên cần gắn với hậu quả thực tế.

### 14.2. Rate-monotonic và earliest-deadline-first

Hai chính sách thường được dùng trong phân tích thời gian thực:

- **Rate-monotonic scheduling (RMS):** với một số giả định, tác vụ có chu kỳ ngắn hơn được gán ưu tiên tĩnh cao hơn.
- **Earliest-deadline-first (EDF):** tác vụ có deadline gần nhất được ưu tiên trước; ưu tiên có tính động.

Đây là các thuật toán có giả định về tác vụ, thời gian thực thi và tài nguyên. Không thể áp dụng kết luận về khả năng schedulable nếu bỏ qua blocking, overhead, deadline không đồng bộ, đa lõi hoặc tài nguyên dùng chung.

## 15. Ưu tiên trong hệ thống đa lõi

Trên máy đa lõi, nhiều tác vụ có thể chạy đồng thời. Bộ lập lịch cần quyết định không chỉ tác vụ nào chạy trước mà còn chạy trên lõi nào.

Các yếu tố ảnh hưởng:

- **CPU affinity:** giới hạn hoặc ưu tiên một tác vụ chạy trên một tập lõi.
- **Load balancing:** phân phối tác vụ runnable giữa các lõi.
- **Cache locality:** giữ tác vụ gần dữ liệu/cache mà nó thường dùng.
- **NUMA locality:** ưu tiên lõi gần vùng bộ nhớ mà tác vụ truy cập.
- **Core specialization:** dành một số lõi cho tác vụ hoặc loại tải nhất định.
- **SMT/hyper-threading:** nhiều CPU logic có thể chia sẻ tài nguyên của một lõi vật lý.

Một tác vụ ưu tiên cao vẫn có thể chờ nếu các lõi được phép chạy nó đều bận, bị giới hạn bởi affinity hoặc CPU quota. Ngược lại, một tác vụ có thể chạy trên lõi rảnh dù tác vụ khác có mức ưu tiên cao hơn nhưng không đủ điều kiện trên lõi đó theo chính sách.

### 15.1. Fairness trong nhóm lõi

Nếu một nhóm được phép chạy trên tất cả lõi còn nhóm khác bị giới hạn một lõi, tỷ lệ CPU share không thể được hiểu như chia đều giữa mọi tác vụ. Phạm vi CPU được phép dùng là một phần của điều kiện fairness.

Khi đo, cần ghi nhận số CPU logic khả dụng, affinity, quota và thời gian runnable. So sánh CPU time tuyệt đối mà không xét phạm vi tài nguyên có thể dẫn đến kết luận sai.

## 16. Ưu tiên theo nhóm, container và giới hạn tài nguyên

Hệ điều hành hoặc nền tảng điều phối có thể áp dụng chính sách CPU ở cấp nhóm:

- Nhóm tiến trình hoặc user.
- Container, cgroup hoặc job.
- Máy ảo và virtual CPU.
- Tenant hoặc workload trong nền tảng dịch vụ.

Một nhóm có thể có **weight/share** để chia phần CPU tương đối với nhóm khác, hoặc **quota/budget** giới hạn lượng CPU có thể sử dụng trong một khoảng thời gian. Weight và quota là hai khái niệm khác nhau: weight quyết định tỷ lệ tương đối khi cạnh tranh; quota đặt giới hạn sử dụng tối đa theo cửa sổ/chính sách.

Một tiến trình có priority cao bên trong container vẫn có thể bị giới hạn bởi quota của container. Khi quota cạn, tiến trình có thể bị throttled cho đến kỳ cấp ngân sách tiếp theo. Vì vậy, chẩn đoán độ trễ cần xem cả priority thread và giới hạn ở lớp nhóm.

## 17. Những cách giảm starvation

Không có một kỹ thuật duy nhất phù hợp cho mọi workload. Một số lựa chọn:

1. **Aging:** tăng ưu tiên khi thời gian chờ kéo dài.
2. **Bounded priority:** giới hạn khoảng cách giữa mức ưu tiên hoặc hạn chế việc đặt ưu tiên cực cao.
3. **Time slicing:** cấp quantum cho các tác vụ cùng lớp để tránh một tác vụ giữ CPU quá lâu.
4. **Fair share/weighted scheduling:** bảo đảm nhóm runnable nhận phần CPU theo trọng số.
5. **Admission control:** không nhận thêm tải vượt khả năng phục vụ hoặc ngân sách thời gian.
6. **Queue discipline:** tránh để yêu cầu ưu tiên thấp bị vượt qua vô hạn; có thể dùng FIFO, deadline hoặc quota theo nhóm.
7. **Giảm thời gian giữ khóa:** giúp tác vụ đang chặn người khác nhanh chóng nhả tài nguyên.
8. **Priority inheritance/ceiling:** kiểm soát inversion khi tác vụ cao chờ khóa do tác vụ thấp giữ.
9. **Tách workload:** tránh tác vụ nền hoặc I/O chậm chiếm hết worker của nhóm quan trọng.

Các kỹ thuật này có thể xung đột. Ví dụ, aging quá mạnh có thể làm tác vụ nền tăng ưu tiên tới mức cạnh tranh với tác vụ deadline; fair share có thể không phù hợp với hard real-time nếu không xét deadline. Cần chọn theo mục tiêu hệ thống.

## 18. Thiết kế và chẩn đoán chính sách ưu tiên

Khi một tác vụ phản hồi chậm hoặc có dấu hiệu bị bỏ đói, hãy xác định:

1. Đơn vị được lập lịch là thread, process, task hay worker runtime?
2. Nó có thực sự runnable trong khoảng thời gian bị chậm không?
3. Priority được gán ở cấp nào và quy ước cao/thấp ra sao?
4. Scheduler là preemptive, cooperative hay kết hợp?
5. Có tác vụ ưu tiên cao liên tục chiếm CPU không?
6. Có lock hoặc tài nguyên do tác vụ ưu tiên thấp giữ không?
7. Có aging, time slicing hoặc fair share không?
8. CPU affinity, quota, container hoặc giới hạn nhóm có làm giảm CPU khả dụng không?
9. Tác vụ có deadline, period hoặc WCET đã biết không?
10. Độ trễ đến từ chờ CPU, I/O, lock hay queue?

### Dấu hiệu và hướng điều tra

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Tác vụ runnable lâu nhưng CPU time gần bằng 0 | Starvation, strict priority, affinity hoặc quota. |
| Tác vụ cao ưu tiên nhưng vẫn blocked | Priority inversion, lock hoặc I/O dependency. |
| Tác vụ nền chỉ chạy khi tải thấp | Fairness yếu hoặc ưu tiên cao liên tục chiếm CPU. |
| Độ trễ tăng theo từng đợt quota | CPU throttling ở cấp nhóm/container. |
| Một lõi quá tải trong khi lõi khác rảnh | Affinity, load balancing hoặc giới hạn tập lõi. |
| Tác vụ thời gian thực miss deadline | WCET, blocking, jitter, interrupt load hoặc phân tích schedulability chưa đủ. |
| Tác vụ có CPU share công bằng nhưng response time xấu | Quantum, queueing, I/O, lock hoặc yêu cầu latency không phù hợp. |

Nên đo waiting time, CPU time, runnable duration, lock wait, deadline miss và phân phối latency thay vì chỉ nhìn mức CPU tổng thể.

## 19. Ví dụ xuyên suốt: dịch vụ có tác vụ tương tác và nền

Giả sử một dịch vụ có ba loại công việc:

- Xử lý yêu cầu tương tác cần phản hồi nhanh.
- Worker xử lý dữ liệu nền.
- Tác vụ ghi log và thống kê có thể trì hoãn.

Một chính sách có thể:

1. Đặt giới hạn đồng thời cho yêu cầu tương tác để tránh chúng chiếm toàn bộ worker.
2. Dành phần CPU hoặc worker tối thiểu cho xử lý nền.
3. Cho tác vụ log chạy ở mức thấp nhưng dùng aging hoặc fair share để chúng vẫn tiến triển.
4. Không để worker giữ lock trong lúc chờ I/O dài.
5. Tách queue theo loại công việc và áp dụng backpressure khi queue đầy.
6. Theo dõi p95/p99 của yêu cầu tương tác cùng maximum wait của tác vụ nền.

~~~mermaid
flowchart TD
    A["Yêu cầu đến"]
    B{"Phân loại công việc"}
    C["Tương tác<br/>latency mục tiêu"]
    D["Xử lý nền<br/>fair share / giới hạn"]
    E["Log và thống kê<br/>ưu tiên thấp + aging"]
    F["Scheduler / worker pools"]
    G["CPU và tài nguyên"]
    A --> B
    B --> C --> F
    B --> D --> F
    B --> E --> F
    F --> G
~~~

Chính sách này không bảo đảm mọi deadline nếu không có phân tích tải, nhưng thể hiện cách cân bằng phản hồi nhanh với tiến triển của công việc nền. Nếu log có yêu cầu không mất dữ liệu, cần thêm cơ chế lưu đệm và flush bền vững; priority thấp không thể thay thế bảo đảm lưu trữ.

## 20. Những nhầm lẫn thường gặp

**“Ưu tiên cao nghĩa là luôn chạy trước.”** Không. Tác vụ vẫn có thể blocked, bị giới hạn quota, không có lõi phù hợp hoặc chờ tài nguyên.

**“Công bằng nghĩa là mọi tác vụ nhận cùng lượng CPU.”** Không. Fairness có thể theo trọng số, nhóm, nhu cầu hoặc chính sách deadline.

**“Tác vụ CPU thấp chắc chắn bị starvation.”** Không. Nó có thể dành phần lớn thời gian blocked và không runnable.

**“Aging loại bỏ mọi starvation.”** Không. Aging chỉ giúp trong những điều kiện và chính sách cụ thể; deadlock, tài nguyên bị giữ vô hạn hoặc giới hạn hệ thống vẫn có thể ngăn tiến triển.

**“Priority inversion là deadlock.”** Không. Priority inversion là tác vụ ưu tiên cao bị chặn bởi tác vụ thấp giữ tài nguyên; hệ thống vẫn có thể tiến triển nếu tác vụ giữ tài nguyên được chạy.

**“Priority inheritance tăng ưu tiên của mọi tác vụ đang chờ.”** Không. Cơ chế thường nâng ưu tiên của tác vụ đang giữ mutex mà tác vụ cao đang chờ, theo quy tắc của nền tảng.

**“Fair scheduler bảo đảm deadline.”** Không. Fair share và deadline scheduling tối ưu các mục tiêu khác nhau.

**“CPU có nhiều lõi thì starvation không thể xảy ra.”** Không. Affinity, quota, contention và chính sách ưu tiên vẫn có thể làm một tác vụ không được chạy.

**“Tăng priority là cách sửa mọi vấn đề chậm.”** Không. Nếu nguyên nhân là I/O, lock, quota hoặc queue, tăng priority có thể làm tác vụ khác xấu hơn mà không giải quyết nút thắt.

## 21. Tình huống tự kiểm tra

**Tình huống A — Strict priority.** Một tác vụ mức thấp luôn runnable; tác vụ mức cao liên tục đến và chiếm CPU. Tác vụ thấp có thể chờ vô hạn không? **Có.** Đây là nguy cơ starvation trong chính sách ưu tiên nghiêm ngặt.

**Tình huống B — Aging.** Một tác vụ chờ càng lâu thì effective priority tăng dần. Kỹ thuật này nhằm giải quyết vấn đề gì? **Giảm starvation bằng cách tăng cơ hội được phục vụ cho tác vụ chờ lâu.**

**Tình huống C — Fair share theo thread.** Ứng dụng A tạo 50 thread, ứng dụng B tạo 1 thread. Nếu chia đều theo thread, A có thể nhận phần CPU tổng lớn hơn không? **Có.** Muốn công bằng giữa ứng dụng, cần chọn đơn vị chia sẻ ở cấp process/nhóm/tenant phù hợp.

**Tình huống D — Priority inversion.** L giữ mutex, H ưu tiên cao chờ mutex, M ưu tiên trung bình chiếm CPU. Vì sao H vẫn chưa chạy được? **Vì L chưa được chạy để nhả mutex; M có thể làm L bị trì hoãn.**

**Tình huống E — Priority inheritance.** Khi H chờ mutex do L giữ, hệ thống nâng ưu tiên L. Mục tiêu là gì? **Giúp L được chạy để hoàn tất vùng tới hạn và nhả khóa sớm hơn.**

**Tình huống F — Fairness và deadline.** Một scheduler chia CPU đều nhưng tác vụ điều khiển vẫn miss deadline. Điều đó có mâu thuẫn không? **Không.** Chia đều CPU không bảo đảm thời gian hoàn tất của tác vụ có deadline.

**Tình huống G — Container throttling.** Thread có priority cao nhưng container đã hết CPU quota trong kỳ. Nó có thể tiếp tục bị chặn chạy không? **Có.** Giới hạn nhóm có thể áp dụng bên ngoài priority của thread.

**Tình huống H — Tác vụ không runnable.** Một luồng chờ I/O lâu và CPU time thấp. Có thể kết luận scheduler bỏ đói nó không? **Chưa.** Cần phân biệt thời gian blocked với thời gian runnable nhưng không được cấp CPU.

## 22. Ghi nhớ

**Priority** quyết định mức ưu tiên tương đối; **fairness** mô tả cách chia cơ hội/tài nguyên giữa những đơn vị đủ điều kiện; **starvation** là tình trạng một đơn vị không tiến triển vì liên tục không được phục vụ. Ưu tiên tĩnh dễ phân tích nhưng có thể bỏ đói; ưu tiên động và aging có thể cải thiện khả năng tiến triển nhưng cần chính sách giới hạn rõ.

Hãy phân biệt preemptive với cooperative scheduling, công bằng theo thread với công bằng theo nhóm, và priority inversion với deadlock. Khi tác vụ ưu tiên cao bị chặn bởi mutex do tác vụ thấp giữ, priority inheritance hoặc ceiling có thể giúp; trong hệ thống thời gian thực vẫn phải phân tích deadline, thời gian chặn và tải xấu nhất. Đánh giá scheduler cần đo waiting time, CPU share, latency, throughput và deadline miss trong đúng phạm vi tài nguyên. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
