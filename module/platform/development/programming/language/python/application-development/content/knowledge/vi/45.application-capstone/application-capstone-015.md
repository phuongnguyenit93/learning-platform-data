# Chạy kiểm thử đồng thời và mô phỏng lỗi với worker thực để kiểm chứng tính đúng và dọn dẹp

> **Trọng tâm bài học:** Phân tích tính đúng của xử lý đồng thời và dọn dẹp bằng danh tính job, attempt, quyền công bố và quyền sở hữu tài nguyên. **Nguyên tắc cốt lõi:** Kết luận phải gắn với bất biến và phạm vi bằng chứng; một vết tĩnh đúng không thay thế bằng chứng về vòng đời worker thực.

## Mục tiêu học tập

- Phân biệt bằng chứng từ gọi đồng bộ, chế độ eager, vết tổng hợp và vòng đời worker thực.
- Xác định bất biến về tính duy nhất, kết quả nghiệp vụ và quyền sở hữu tài nguyên cho ứng dụng hư cấu.
- Tính số attempt active và đối chiếu kết quả theo từng job trên một vết hữu hạn đã cho.
- Phân loại hậu điều kiện của ngoại lệ trước công bố và lỗi dọn dẹp sau công bố.
- Lập hồ sơ nghiệm thu tĩnh tách biệt kết quả nghiệp vụ, kết cục tài nguyên và phần chưa có bằng chứng.

Trong đồ án ứng dụng Python, một tác vụ trả về giá trị đúng chưa đủ để kết luận toàn bộ luồng nền đúng. Hai yêu cầu có thể xen kẽ, một thông điệp có thể dẫn tới nhiều lần xử lý, kết quả nghiệp vụ có thể đã được lưu trong khi tài nguyên tạm chưa được giải phóng. Cần tách các nghĩa của “xong” trước khi nói tới kiểm chứng.

Bài này dùng **phân tích thiết kế và các vết sự kiện tổng hợp hữu hạn** của một ứng dụng hư cấu do nhóm đồ án sở hữu. Không có worker, broker, cơ sở dữ liệu hay dịch vụ nào được chạy hoặc tác động. Các ngoại lệ bên dưới chỉ là giả định trên giấy; số thứ tự trong bảng là thứ tự logic, không phải thời gian đo. Không có mã thực thi, kịch bản gây lỗi hoặc kết quả kiểm thử thực tế. Mục đích là xác định tính đúng cần chứng minh, cách đọc bằng chứng và giới hạn của mô phỏng so với vòng đời worker thực.

## 1. Chốt hợp đồng của ứng dụng trước khi xét sự đồng thời

Ứng dụng hư cấu **Sổ Tổng Hợp** nhận yêu cầu tạo bản tổng hợp số lượng cho một lô dữ liệu bất biến. Giao diện có thể là CLI hoặc API; phần xử lý nền dùng Python. Người dùng nhận một `job_id` để xem trạng thái, thay vì giữ phiên yêu cầu mở trong suốt công việc.

Mỗi yêu cầu mang ba giá trị nghiệp vụ:

- `request_key`: định danh yêu cầu logic; hai lần gửi lại cùng khóa và cùng nội dung phải tham chiếu cùng một job.
- `input_version`: phiên bản dữ liệu đầu vào đã chốt, để hai lần xử lý không vô tình đọc hai tập dữ liệu khác nhau.
- `format_version`: phiên bản định dạng của bản tổng hợp, là một phần của hợp đồng kết quả.

Nếu cùng `request_key` nhưng nội dung khác, ứng dụng từ chối sự mâu thuẫn theo hợp đồng, không âm thầm trả kết quả của yêu cầu cũ. Một job có thể có nhiều lần xử lý, gọi là **attempt**, nhưng chỉ được có một kết quả có hiệu lực cho bộ đầu vào đã chốt.

### Bộ dữ liệu nhỏ để suy luận

Ba job độc lập thuộc phạm vi minh họa `R01`:

| Job | Các số lượng đầu vào | Kết quả mong đợi | Tệp kết quả logic |
|---|---|---:|---|
| J1 | 8, 12 | 20 | F1 |
| J2 | 14, 16 | 30 | F2 |
| J3 | 21, 29 | 50 | F3 |

Giới hạn của mô hình là **ba job, tối đa hai attempt đang xử lý tại một thời điểm**. Đây chỉ là giới hạn minh họa tính đúng, không phải đề xuất cấu hình triển khai hay một bài đánh giá tải. Các ca ngoại lệ ở phần sau độc lập với vết thành công này, không cộng dồn kết quả giữa các ca.

Ứng dụng chọn các quy tắc sau:

1. Kết quả cuối có nội dung xác định từ phiên bản đầu vào và định dạng đã chốt.
2. Trạng thái `SUCCEEDED` của job chỉ được công bố khi có tham chiếu tới kết quả hoàn chỉnh, đọc được theo hợp đồng lưu trữ của ứng dụng.
3. Ngoại lệ nghiệp vụ trước điểm công bố không được làm xuất hiện kết quả thành công một phần.
4. Lỗi dọn dẹp không được bị che giấu chỉ vì tính toán nghiệp vụ thành công.
5. Dọn dẹp chỉ tác động tài nguyên tạm mà attempt hoặc phạm vi minh họa thực sự sở hữu; kết quả cuối và tài nguyên của chủ thể khác được giữ nguyên.

Những quy tắc này là lựa chọn thiết kế của đồ án, không phải mặc định do Celery, Python hoặc cơ sở dữ liệu tự cung cấp.

## 2. Worker thực, eager và gọi đồng bộ cung cấp bằng chứng khác nhau

“Worker thực” chỉ một thành phần thực thi có vòng đời tiếp nhận công việc, thực thi và kết thúc riêng. Nó không đồng nghĩa với “chạy song song bằng nhiều tiến trình”. Cần phân biệt loại thành phần với mức độ đồng thời thực sự được quan sát.

| Cách xử lý về mặt khái niệm | Có thể giúp xem xét điều gì? | Không đủ để kết luận điều gì? |
|---|---|---|
| Gọi trực tiếp hàm nghiệp vụ | Đầu vào, phép tính, phân loại ngoại lệ của hàm | Đường đi qua hàng đợi, ranh giới tiến trình, vòng đời worker |
| Chế độ eager của hệ thống tác vụ | Hành vi mô phỏng lời gọi tác vụ trong phía gọi | Tương đương với việc worker nhận và xử lý thông điệp |
| Worker tích hợp trong luồng riêng | Có vòng đời worker, khác với gọi trực tiếp | Tự động tương đương môi trường nhiều tiến trình hoặc triển khai phát hành |
| Worker ở tiến trình riêng | Có ranh giới tiến trình thực | Tự động có hai attempt chồng lấp hoặc đã bao phủ mọi thứ tự xen kẽ |
| Bảng sự kiện tổng hợp trong bài | Kiểm tra tính nhất quán của thiết kế trên vết đã nêu | Chứng minh bất kỳ worker hay hệ thống thực nào đã chạy đúng |

Tài liệu Celery mô tả eager là sự mô phỏng có khác biệt với worker. Tài liệu cũng phân biệt fixture `celery_worker` chạy worker trong một luồng riêng. Vì vậy, tên fixture hoặc nhãn “integration” chưa mô tả đủ mô hình thực thi. Các cơ chế kiểm thử được tài liệu nêu không phải một API có thể tùy ý trộn lẫn. [Nguồn: Celery, Testing with Celery](https://docs.celeryq.dev/en/stable/userguide/testing.html).

Từ đó có hai câu hỏi độc lập:

- **Đúng đường đi chưa?** Lời gọi đã đi qua ranh giới thực thi nào, hay chỉ là mô phỏng?
- **Đúng tình huống đồng thời chưa?** Có bằng chứng cho các khoảng xử lý chồng lấp cần xét, hay hai công việc vẫn hoàn toàn nối tiếp?

Một cấu hình ghi “hai slot” chỉ nêu khả năng của cấu hình. Nó không chứng minh hai công việc cụ thể đã chồng lấp. Ngược lại, hai lời gọi có thời gian sống chồng nhau cũng chưa chứng minh phần cập nhật dùng chung đã tương tác theo thứ tự cần xét. Trong bài, ta chỉ phân tích các khoảng logic được ghi rõ, không biến chúng thành quan sát thực nghiệm.

## 3. Bốn vòng đời không nên gộp thành một cờ hoàn tất

### Job nghiệp vụ

Mô hình riêng của Sổ Tổng Hợp:

`QUEUED → RUNNING → SUCCEEDED` hoặc `QUEUED → RUNNING → FAILED`.

`FAILED` ở đây là kết thúc nghiệp vụ theo hợp đồng của ca đang xét. Nếu một attempt được phép xử lý lại, job chưa nhất thiết kết thúc; cần xem quy tắc của ca đó. Trạng thái cuối không được một attempt cũ tự ý ghi lùi về `RUNNING`.

### Attempt xử lý

Một attempt có danh tính riêng, chẳng hạn `A1` của J1. Các mốc logic gồm: được tiếp nhận, có quyền xử lý, tạo tài nguyên tạm, tạo ứng viên kết quả, công bố hoặc từ bỏ, giải phóng tài nguyên của mình, kết thúc.

Danh tính job giữ ổn định qua các lần xử lý; danh tính attempt phân biệt các chủ thể có thể cùng xuất hiện. Không dùng một biến toàn cục trong tiến trình gọi để thay cho quyền sở hữu bền vững giữa các tiến trình.

### Dọn dẹp tài nguyên

Dọn dẹp có trạng thái riêng: `NOT_NEEDED`, `PENDING`, `CLEAN` hoặc `NEEDS_REVIEW`. Một job có thể là `SUCCEEDED` nhưng tài nguyên tạm vẫn `NEEDS_REVIEW`. Bảng nghiệm thu phải giữ cả hai thông tin, thay vì ghi chung “pass”.

### Worker

Ở mức khái niệm, vòng đời worker gồm khởi tạo, sẵn sàng, tiếp nhận, thực thi, ngừng tiếp nhận theo chính sách, xử lý phần đang chạy và kết thúc. Vòng đời này rộng hơn một lời gọi hàm. Tài liệu Celery phân biệt các kiểu shutdown; warm shutdown cho phép công việc đang thực thi hoàn tất. Chi tiết phụ thuộc pool và phiên bản, nên không thể suy ra “worker đã kết thúc sạch” chỉ từ việc một tác vụ trả về. [Nguồn: Celery, Workers Guide](https://docs.celeryq.dev/en/stable/userguide/workers.html#worker-shutdown).

Trong một hồ sơ bằng chứng thực tế, sự sẵn sàng và kết thúc của worker phải có bằng chứng riêng. Bài này không tạo hồ sơ đó và không hướng dẫn thao tác với worker.

Ngoài ra, trạng thái backend của thư viện không phải toàn bộ trạng thái nghiệp vụ. Chẳng hạn, Celery dùng `PENDING` cả khi tác vụ chờ xử lý lẫn khi mã tác vụ chưa được biết đến. [Nguồn: Celery, States](https://docs.celeryq.dev/en/stable/userguide/tasks.html#states). Vì vậy, “backend chưa có kết quả” không tự động có nghĩa là “job chưa tạo tác động”.

### Sơ đồ quan hệ giữa vòng đời worker và một attempt

```mermaid
flowchart TD
    W0["Worker khởi tạo"] --> W1["Worker sẵn sàng"]
    W1 --> W2["Tiếp nhận công việc"]
    W2 --> A0["Attempt có quyền xử lý"]
    A0 --> A1["Tạo tài nguyên tạm có chủ sở hữu"]
    A1 --> A2["Chuẩn bị ứng viên kết quả"]
    A2 --> P{"Quyết định công bố được chấp nhận?"}
    P -->|Có| S["Giữ kết quả chính thức và SUCCEEDED"]
    P -->|Không, đã có kết quả phù hợp| D["Từ bỏ ứng viên riêng"]
    A1 -->|Ngoại lệ ứng dụng trước công bố| F["Không công bố kết quả một phần"]
    S --> C["Ghi kết cục dọn tài nguyên của attempt"]
    D --> C
    F --> C
    C --> A3["Attempt kết thúc"]
    A3 --> W1
    W1 -->|Theo chính sách kết thúc| W3["Ngừng tiếp nhận và xử lý phần còn lại"]
    W3 --> W4["Ghi kết cục tài nguyên thuộc worker"]
    W4 --> W5["Worker kết thúc"]
```

Đây là sơ đồ thiết kế, không phải vết quan sát. Nhánh dọn attempt có thể ghi `CLEAN` hoặc `NEEDS_REVIEW`; cả hai đều có thể đi tới kết thúc attempt nhưng chỉ nhánh thứ nhất đạt tiêu chí sạch. Đường quay về sẵn sàng cho thấy một worker có thể xử lý nhiều attempt, còn việc worker kết thúc cần hồ sơ riêng. Sơ đồ không thể hiện mọi trường hợp tiếp nhận hoặc shutdown của một framework cụ thể.

## 4. Bất biến là điểm tựa để đánh giá một vết

Một **bất biến** là điều phải đúng tại mọi mốc mà hợp đồng cho phép quan sát, hoặc tại một mốc kết thúc được chỉ định rõ. Viết “không lỗi” quá mơ hồ; các điều kiện sau có thể kiểm tra bằng dữ kiện cụ thể.

| Mã | Điều kiện của Sổ Tổng Hợp | Mốc áp dụng |
|---|---|---|
| I1 | Một `request_key` hợp lệ và cùng nội dung tham chiếu đúng một job | Sau khi tiếp nhận yêu cầu được xác nhận |
| I2 | Mỗi job có không quá một kết quả có hiệu lực | Mọi mốc công bố |
| I3 | Giá trị kết quả bằng phép tính từ phiên bản đầu vào đã chốt | Khi job thành công |
| I4 | `SUCCEEDED` luôn có tham chiếu kết quả hoàn chỉnh; job thất bại trước công bố không có kết quả có hiệu lực | Mọi trạng thái cuối |
| I5 | Attempt không sở hữu tài nguyên không được dọn tài nguyên đó | Mọi hành động dọn dẹp trong mô hình |
| I6 | Mỗi tài nguyên tạm đã tạo đều có kết cục: đã giải phóng hoặc còn tồn đọng được ghi rõ | Khi kết thúc đánh giá dọn dẹp |
| I7 | Số attempt xử lý đồng thời không vượt quá hai trong mô hình hữu hạn này | Từng mốc của các vết R01 |

I6 không có nghĩa “đã ghi lỗi dọn dẹp thì xem như sạch”. Nếu còn tồn đọng được ghi rõ, khả năng phát hiện đạt yêu cầu nhưng tiêu chí sạch vẫn chưa đạt.

### Chọn điểm công bố có ý nghĩa

Trong mô hình, nội dung ứng viên hoàn chỉnh và bản ghi công bố cùng thuộc một miền giao dịch của kho dữ liệu hư cấu. Quyết định công bố kết quả có hiệu lực và chuyển job sang `SUCCEEDED` là một thay đổi nguyên tử theo hợp đồng kho đó. Trước quyết định này, ứng viên chưa được người dùng nhìn thấy như một kết quả chính thức.

Đây là giả định quan trọng để đọc các bảng, không phải một tính chất mặc định của mọi hệ thống lưu trữ. Nếu sản phẩm đặt tệp ở một kho riêng và trạng thái ở cơ sở dữ liệu khác, không được giả định một giao dịch bao trùm cả hai. Thiết kế khi đó phải xác định rõ ứng viên, tham chiếu công bố, tình huống thiếu một nửa và cơ chế đối soát tương ứng. Không dùng câu “đã commit” để ngụ ý mọi tài nguyên ở nơi khác cũng đã nhất quán.

### Đọc rồi ghi chưa phải một quyết định nguyên tử

Với một biến đếm tổng dùng chung ban đầu bằng 0, xét vết sai trên giấy:

| Mốc | Chủ thể A | Chủ thể B | Giá trị đã lưu |
|---:|---|---|---:|
| 1 | Đọc 0 | | 0 |
| 2 | | Đọc 0 | 0 |
| 3 | Ghi 20 | | 20 |
| 4 | | Ghi 30 từ giá trị đã đọc | 30 |

Cả hai phép cộng cục bộ đều đúng nhưng tổng cuối phải là 50, không phải 30. Vết này minh họa mất cập nhật trong một thiết kế ngây thơ, không phải một lỗi đã tái hiện trên cơ sở dữ liệu cụ thể.

Trong Sổ Tổng Hợp, nguồn sự thật là các kết quả đã công bố theo từng job, không phải bộ đếm do từng attempt đọc rồi ghi lại. Tổng hiển thị có thể được suy ra từ tập kết quả đó. Nếu có lưu thêm tổng dẫn xuất, nó cần hợp đồng nhất quán riêng; chỉ chuyển phép cộng sang hàm khác không giải quyết tính nguyên tử.

Khi ánh xạ sang PostgreSQL, ràng buộc duy nhất có thể bảo vệ tính duy nhất của khóa trong bảng; mức cô lập xác định những tương tác giao dịch được phép. Hai khái niệm này không thay thế nhau. Serializable yêu cầu hiệu ứng tương đương một thứ tự tuần tự của các giao dịch đã thành công, còn các mức khác có bảo đảm khác. [Nguồn: PostgreSQL, Unique Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS), [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html). Việc chọn ràng buộc và giao dịch trong một triển khai cụ thể vẫn phải bảo vệ đúng I1–I4, không chỉ dựa vào tên mức cô lập.

## 5. Đọc một vết đồng thời hữu hạn thành công

Trong bảng sau, `active` là số attempt đã bắt đầu xử lý nhưng chưa kết thúc. Một attempt còn dọn dẹp vẫn được tính là active. Mỗi dòng là một sự kiện logic tổng hợp.

| Mốc | Sự kiện giả định | Active | Kết quả có hiệu lực |
|---:|---|---:|---|
| 1 | A1 của J1 bắt đầu, sở hữu T1 | 1 | Không có |
| 2 | A2 của J2 bắt đầu, sở hữu T2 | 2 | Không có |
| 3 | A2 tạo ứng viên 30 | 2 | Không có |
| 4 | A1 tạo ứng viên 20 | 2 | Không có |
| 5 | A2 công bố F2 và J2 thành công | 2 | J2: 30 |
| 6 | A2 giải phóng T2 rồi kết thúc | 1 | J2: 30 |
| 7 | A3 của J3 bắt đầu, sở hữu T3 | 2 | J2: 30 |
| 8 | A1 công bố F1 và J1 thành công | 2 | J1: 20; J2: 30 |
| 9 | A1 giải phóng T1 rồi kết thúc | 1 | J1: 20; J2: 30 |
| 10 | A3 tạo ứng viên 50, công bố F3 và J3 thành công | 1 | J1: 20; J2: 30; J3: 50 |
| 11 | A3 giải phóng T3 rồi kết thúc | 0 | J1: 20; J2: 30; J3: 50 |

Có thể rút ra các kết luận **trong phạm vi vết**:

- A1 và A2 có khoảng xử lý logic chồng lấp: A2 bắt đầu trước khi A1 kết thúc. A1 và A3 cũng vậy.
- Thứ tự kết thúc J2, J1, J3 khác thứ tự bắt đầu J1, J2, J3 nhưng không vi phạm hợp đồng.
- Active nhận các giá trị 0, 1, 2; không vượt giới hạn hai.
- Tập job thành công có ba phần tử khác nhau. Tổng kết quả là `20 + 30 + 50 = 100`, không phải tổng số thông điệp hay số lần hàm được gọi.
- Sau mốc 11, T1, T2, T3 đã được giải phóng; F1, F2, F3 vẫn còn và là kết quả cần giữ.

Không có đủ căn cứ để kết luận tốc độ, độ ổn định lâu dài, khả năng xử lý tải hoặc tính đúng cho mọi lịch chạy. Ngay cả trong mô hình, một vết thành công cũng chưa xét trùng lặp, ngoại lệ và lỗi dọn dẹp.

## 6. Trùng lặp và quyền công bố: nhiều attempt, một hiệu ứng

Tài liệu Celery khuyến khích tác vụ có tính idempotent vì một công việc có thể được xử lý nhiều lần trong các điều kiện giao nhận tương ứng. Acknowledgment của thông điệp và commit nghiệp vụ là hai mốc khác nhau; chính sách giao nhận không tự làm hiệu ứng ứng dụng chỉ xảy ra một lần. [Nguồn: Celery, Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

Trong mô hình riêng của Sổ Tổng Hợp, tính idempotent được hiểu là: cùng job và cùng phiên bản đầu vào có thể có nhiều attempt, nhưng không sinh thêm kết quả có hiệu lực hoặc làm thay đổi kết quả đã công bố. Không khẳng định toàn bộ phép tính chỉ được thực hiện một lần.

Xét ca độc lập `D01`: J1 chưa có kết quả, hai attempt A và B cùng tham chiếu J1. Mỗi attempt có tài nguyên tạm riêng TA và TB. Quyết định công bố có điều kiện tại kho dữ liệu là điểm phân xử duy nhất; “tôi từng đọc thấy chưa có kết quả” không cấp quyền công bố mãi mãi.

| Mốc | A | B | Kết quả chính thức của J1 |
|---:|---|---|---|
| 1 | Chuẩn bị ứng viên 20, sở hữu TA | | Không có |
| 2 | | Chuẩn bị ứng viên 20, sở hữu TB | Không có |
| 3 | Quyết định công bố được chấp nhận | | Một kết quả 20 |
| 4 | | Quyết định công bố không được chấp nhận vì J1 đã có kết quả phù hợp | Vẫn một kết quả 20 |
| 5 | Giải phóng TA, kết thúc | | Vẫn một kết quả 20 |
| 6 | | Giải phóng TB, kết thúc; không xóa kết quả của A | Vẫn một kết quả 20 |

Đối chiếu I2 bằng số kết quả có hiệu lực, không bằng số attempt. B có thể ghi nhận “đã có kết quả phù hợp” ở lịch sử attempt; nó không được chuyển J1 sang thất bại chỉ vì mình không giành được quyền công bố.

Một kết quả sẵn có nhưng khác phiên bản hoặc khác nội dung không nên được coi là trường hợp trùng lặp thành công. Đó là sự mâu thuẫn cần giữ bằng chứng và phân loại riêng. Tương tự, nếu ứng dụng có cơ chế quyền sở hữu theo phiên bản, một attempt cũ không được công bố bằng quyền đã hết hiệu lực. Các quy tắc này phải là một phần của quyết định nguyên tử, không chỉ là lời nhắc trong log.

Dọn dẹp cũng cần tính lặp an toàn: với tài nguyên đã được giải phóng đúng, việc ghi nhận lại kết cục không được trở thành lý do mở rộng phạm vi xóa. “Không tìm thấy TA” có thể phù hợp với một lần giải phóng trước đó; “không xác định được chủ sở hữu” là tình huống khác, không được suy diễn thành quyền dọn.

## 7. Ngoại lệ giả định: tách tác động nghiệp vụ khỏi hậu quả dọn dẹp

Các tên ngoại lệ sau là tên hư cấu của ứng dụng. Bảng chỉ mô tả nhánh trạng thái để đọc, không nêu cách tạo ngoại lệ trong một hệ thống đang chạy.

| Ca độc lập | Giả định trên giấy | Kết cục nghiệp vụ mong đợi | Kết cục tài nguyên mong đợi |
|---|---|---|---|
| E1 | `InvalidBatch` xảy ra trước khi tạo tài nguyên tạm | J1 thất bại; không có kết quả có hiệu lực | `NOT_NEEDED`; không có tài nguyên để giải phóng |
| E2 | `ReportFormatError` xảy ra sau khi tạo T1, trước công bố | J1 thất bại; không có kết quả có hiệu lực | T1 được giải phóng; trạng thái `CLEAN` |
| E3 | Kết quả 20 đã công bố; `TempReleaseError` xuất hiện khi giải phóng T1 | J1 vẫn thành công với đúng một kết quả | T1 còn tồn đọng; trạng thái `NEEDS_REVIEW`; toàn ca chưa đạt tiêu chí sạch |

### Đọc sâu ca E2

Vết giả định gồm năm mốc: attempt có quyền xử lý J1; T1 được tạo và gắn chủ sở hữu; định dạng báo cáo gặp `ReportFormatError`; phần thay đổi chưa công bố bị từ bỏ; T1 được giải phóng và attempt kết thúc.

Dữ kiện đủ cho kết luận mong đợi là: J1 thất bại với loại lỗi nghiệp vụ tương ứng, không có kết quả chính thức, T1 không còn, lịch sử attempt giữ được nguyên nhân. Chỉ nhìn thấy dòng “caught exception” không chứng minh các hậu điều kiện này.

Trong Python, `finally` phục vụ hành động kết thúc khi luồng điều khiển rời cấu trúc tương ứng, kể cả do ngoại lệ. Nếu cleanup lại phát sinh ngoại lệ, cần giữ được ngữ cảnh lỗi ban đầu thay vì chỉ còn thông báo cuối. Đây là cơ sở ngôn ngữ cho việc xem cleanup là một phần của thiết kế, không phải bảo đảm rằng mọi tài nguyên bên ngoài tự biến mất. [Nguồn: Python, Defining Clean-up Actions](https://docs.python.org/3/tutorial/errors.html#defining-clean-up-actions).

### Đọc sâu ca E3

Vết giả định: ứng viên hoàn chỉnh; quyết định công bố J1 thành công với kết quả 20; phần giải phóng T1 báo `TempReleaseError`; hồ sơ ghi T1 còn tồn đọng và attempt kết thúc với cờ cleanup chưa đạt.

Ba kết luận phải đi cùng nhau:

1. Không tính lại hiệu ứng nghiệp vụ chỉ để “chữa” lỗi giải phóng tài nguyên tạm.
2. Không xóa kết quả chính thức để làm cho số tài nguyên còn lại bằng không.
3. Không đánh dấu toàn ca đạt khi vẫn còn T1 cần đối soát.

Một báo cáo trung thực có thể ghi: **nghiệp vụ đạt trong mô hình; dọn dẹp chưa đạt trong mô hình**. Cách ghi này hữu ích hơn một cờ xanh duy nhất.

### Giới hạn của cleanup theo phạm vi ngôn ngữ

Context manager cho phép gắn vòng đời tài nguyên với phạm vi sử dụng; `ExitStack` hỗ trợ quản lý nhiều hành động kết thúc theo thứ tự ngược đăng ký. Đây là các công cụ thiết kế thích hợp khi tài nguyên được sở hữu theo phạm vi. [Nguồn: Python, contextlib](https://docs.python.org/3/library/contextlib.html#contextlib.ExitStack).

Tuy nhiên, việc đóng một handle không đồng nghĩa xóa đối tượng tạm, rollback giao dịch không mặc nhiên xóa tệp ở nơi khác, và kết thúc một attempt không đồng nghĩa kết thúc worker. Các kết cục này cần điều kiện riêng. Bài chỉ xét ngoại lệ ứng dụng trong luồng điều khiển bình thường, không suy rộng bảo đảm `finally` sang mọi kiểu kết thúc môi trường thực thi.

## 8. Sổ sở hữu tài nguyên và hai loại “sạch”

Dọn dẹp đúng cần trả lời được ba câu: **tài nguyên nào, ai sở hữu, phải kết thúc ở trạng thái nào**. Số tài nguyên sau cùng bằng số ban đầu chưa đủ nếu đã xóa nhầm một tài nguyên cũ và để lại một tài nguyên mới.

Sổ tài nguyên trên giấy của vết R01:

| Tài nguyên | Chủ sở hữu | Trước vết | Sau vết thành công | Lý do |
|---|---|---|---|---|
| T1 | R01 / J1 / A1 | Chưa có | Đã giải phóng | Tài nguyên tạm của attempt đã kết thúc |
| T2 | R01 / J2 / A2 | Chưa có | Đã giải phóng | Tương tự T1 |
| T3 | R01 / J3 / A3 | Chưa có | Đã giải phóng | Tương tự T1 |
| F1, F2, F3 | Các job tương ứng | Chưa có | Được giữ | Kết quả nghiệp vụ chính thức |
| X0 | Một phạm vi khác | Có sẵn | Giữ nguyên | Không thuộc quyền dọn của R01 |

Tên T1 hay F1 là ký hiệu logic, không phải đường dẫn để thao tác trên máy. Quyền sở hữu cần là dữ kiện xác định được; chỉ có tiền tố tên giống nhau không đủ chứng minh quyền xóa.

**Hồ sơ dọn dẹp theo attempt** nêu tài nguyên tạm do attempt sở hữu đã được giải phóng hay còn tồn đọng. Để đạt tiêu chí `CLEAN`, không được còn tồn đọng. **Sạch theo vòng đời worker** còn đòi hỏi bằng chứng về tài nguyên thuộc worker và việc nó kết thúc theo hợp đồng. Sổ R01 chỉ cho phép kết luận về tài nguyên của attempt trong mô hình, không cho phép gắn nhãn worker đã dừng sạch.

Các nhóm tài nguyên nên được phân biệt về mặt thiết kế:

- Tài nguyên mượn trong một phạm vi, như phiên giao dịch hoặc handle: hậu điều kiện thường là trả lại hoặc đóng đúng chủ thể.
- Tài nguyên tạm do attempt tạo: hậu điều kiện là không còn hoặc còn tồn đọng được chỉ rõ khi cleanup thất bại.
- Kết quả cuối được công bố: hậu điều kiện là được giữ và tham chiếu hợp lệ theo thời hạn nghiệp vụ.
- Bằng chứng chẩn đoán: có chính sách lưu riêng; không tự xóa chỉ để bảng kiểm kê trở nên trống.

Đối với ca E3, sổ phải giữ dòng T1 ở trạng thái còn tồn đọng và liên kết với lỗi cleanup. Việc ghi nhận đó bảo toàn khả năng đối soát nhưng không thay đổi kết luận chưa sạch. Bài không thực hiện đối soát hay dọn bất kỳ tài nguyên thực nào.

## 9. Đọc bằng chứng và viết kết luận không vượt quá dữ kiện

Một hồ sơ kiểm chứng có ích phân biệt ba lớp thông tin:

| Lớp | Ví dụ dữ kiện cần hiểu | Điều không được suy diễn |
|---|---|---|
| Mô tả môi trường thực thi | Phiên bản ứng dụng, mô hình worker, ranh giới luồng/tiến trình, loại chế độ gọi | Chỉ ghi “worker” là đủ để chứng minh tương đương triển khai |
| Bằng chứng nghiệp vụ và đồng thời | Job, attempt, thứ tự mốc liên quan, phiên bản đầu vào, quyết định công bố, kết quả cuối | Một giá trị trả về đúng chứng minh mọi thứ tự xen kẽ đều đúng |
| Bằng chứng dọn dẹp và vòng đời | Tài nguyên theo danh tính, chủ sở hữu, kết cục, tồn đọng, sự kết thúc worker nếu có | Không thấy thông báo lỗi nghĩa là không còn tài nguyên |

Các trạng thái nghiệp vụ, trạng thái attempt, dữ liệu chính thức và sổ tài nguyên phải giải thích được lẫn nhau. Ví dụ, một job thành công nhưng không có tham chiếu kết quả là mâu thuẫn I4. Một backend báo thành công nhưng không có sổ tài nguyên chưa chứng minh cleanup. Hai dòng “bắt đầu” và “kết thúc” từ các nguồn không có thứ tự so sánh đáng tin cậy cũng chưa đủ xác định phần cập nhật nào xen kẽ.

Trong vết tổng hợp, thứ tự đã được cho sẵn. Với dữ liệu thực tế, quan hệ nhân quả và danh tính quan trọng hơn việc cố sắp mọi dòng log thành một trục thời gian tuyệt đối. Hồ sơ cũng cần phân biệt “chưa có dữ kiện” với “dữ kiện cho thấy không đạt”. Không thay giá trị chưa biết bằng số không.

### Mẫu kết luận phù hợp cho chính bài này

> Phân tích tĩnh vết R01 phù hợp với các bất biến I1–I7 trong những giả định đã nêu. Vết D01 giữ một kết quả có hiệu lực khi có hai attempt. Các nhánh E1–E3 xác định được sự khác nhau giữa thất bại nghiệp vụ và thất bại dọn dẹp. E3 chưa đạt tiêu chí sạch. Chưa có bằng chứng chạy worker thực, đồng thời thực tế hoặc cleanup của vòng đời worker.

Không nên viết “đã chạy kiểm thử với worker thật và toàn bộ đạt”, vì bài không thực hiện điều đó. Cũng không nên viết “hệ thống bảo đảm exactly-once” chỉ vì vết D01 giữ được một kết quả; điều đã xét là hiệu ứng nghiệp vụ theo khóa và phạm vi đã định, không phải số lần mọi thành phần thực thi.

## Sản phẩm mẫu: hồ sơ nghiệm thu tĩnh của Sổ Tổng Hợp

**Bối cảnh và đầu vào:** Nhóm đồ án sở hữu ứng dụng hư cấu Sổ Tổng Hợp. Trong R01, ba khóa K1, K2, K3 lần lượt định danh J1, J2, J3; cùng dùng `input_version=V1` và `format_version=FMT1`. Các cặp số đầu vào giữ nguyên là (8, 12), (14, 16), (21, 29). Ban đầu chưa có job hoặc kết quả của R01; X0 đã tồn tại và thuộc phạm vi khác. Giả định công bố nguyên tử ở mục 4 được giữ nguyên. Đường đi đầu-cuối là tiếp nhận khóa và phiên bản, tham chiếu job, tạo ứng viên, phân xử công bố, ghi trạng thái, ghi kết cục tài nguyên và kết luận theo vết.

**Sản phẩm đầu ra hoàn chỉnh của phần phân tích:** bộ tiêu chí chấp nhận và phiếu kết luận dưới đây. Đây là hồ sơ trên giấy, không phải chương trình, bộ kiểm thử có thể chạy hoặc chứng nhận ứng dụng thực tế.

| Mã | Given: điều kiện đã cho | When: sự kiện giả định | Then: điều kiện phải đối chiếu |
|---|---|---|---|
| AC1 | K1 đã tham chiếu J1 với V1, FMT1 và đầu vào (8, 12) | Tiếp nhận lại K1 với cùng nội dung | Vẫn tham chiếu J1; không tạo thêm job hoặc kết quả có hiệu lực |
| AC2 | K1 đã có nội dung như AC1 | Một yêu cầu cùng K1 nhưng đổi đầu vào thành (8, 13) | Từ chối mâu thuẫn; không thay nội dung hoặc kết quả của J1 |
| AC3 | Trạng thái đầu của R01 và vết 11 mốc ở mục 5 | Đối chiếu đến hết mốc 11 | J1=20/F1, J2=30/F2, J3=50/F3; đúng ba kết quả; active cuối bằng 0, cao nhất bằng 2; T1–T3 đã giải phóng, F1–F3 và X0 được giữ |
| AC4 | Ca D01 độc lập, J1 ban đầu chưa có kết quả | A được công bố, B không được công bố vì đã có kết quả phù hợp | J1 có đúng một kết quả 20; TA và TB được giải phóng đúng chủ sở hữu; B không ghi lùi trạng thái hoặc xóa kết quả của A |
| AC5 | Ca E2 độc lập, T1 đã tạo nhưng chưa công bố | Giả định xuất hiện `ReportFormatError` | J1 thất bại, không có kết quả có hiệu lực, T1 được giải phóng; giữ nguyên nhân ở hồ sơ attempt |
| AC6 | Ca E3 độc lập, J1 đã công bố kết quả 20 | Giả định xuất hiện `TempReleaseError` | J1 vẫn thành công với một kết quả; T1 tồn đọng và cleanup là `NEEDS_REVIEW`; tiêu chí sạch không đạt |

Phiếu đầu ra của **riêng R01**, không cộng với D01 hoặc E1–E3:

| Job / khóa | Phiên bản đầu vào / định dạng | Trạng thái cuối | Kết quả có hiệu lực | Tài nguyên tạm / kết cục |
|---|---|---|---|---|
| J1 / K1 | V1 / FMT1 | `SUCCEEDED` | F1: 20 | T1 / `CLEAN` |
| J2 / K2 | V1 / FMT1 | `SUCCEEDED` | F2: 30 | T2 / `CLEAN` |
| J3 / K3 | V1 / FMT1 | `SUCCEEDED` | F3: 50 | T3 / `CLEAN` |

**Kết luận phiếu:** Ba job khác nhau có tổng kết quả 100; khoảng active logic phù hợp giới hạn hai attempt; không còn T1–T3, không làm thay đổi X0. I2–I7 phù hợp vết đã cho. I1 được nêu thành hợp đồng ở AC1–AC2 nhưng vết R01 không có lần tiếp nhận lặp để đối chiếu riêng quy tắc đó. Không có dữ kiện về tài nguyên thuộc worker hoặc việc worker sẵn sàng và kết thúc. Không đánh dấu phần vòng đời worker là đã đạt.

Bốn lựa chọn thiết kế và lý do:

1. **Khóa yêu cầu gắn với nội dung và phiên bản:** phân biệt gửi lại hợp lệ với mâu thuẫn cùng khóa; tránh dùng một kết quả cũ cho dữ liệu mới.
2. **Công bố có điều kiện ở cùng miền giao dịch giả định:** tạo điểm phân xử chung cho D01 và tránh trạng thái thành công không có kết quả. Nếu bỏ giả định cùng miền, phiếu cần thêm điều kiện đối soát, không được giữ nguyên kết luận.
3. **Kiểm kê theo danh tính thay vì chỉ đếm:** chứng minh T1–T3 được giải phóng và X0 vẫn nguyên, thay vì để hai sai sót xóa nhầm và bỏ sót bù số lượng cho nhau.
4. **Hai cột kết luận nghiệp vụ và cleanup:** nhánh biên E3 giữ sự thật kết quả đã công bố đồng thời báo chưa sạch; không cho phép xử lý lại nghiệp vụ chỉ để che tồn đọng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể trên hồ sơ thiết kế |
|---|---|---|
| Ghi “worker thực đạt” từ một bảng sự kiện hoặc lời gọi eager | Mô phỏng không cung cấp bằng chứng ranh giới thực thi hay vòng đời worker | Đổi thành “vết tĩnh phù hợp các điều kiện đã xét”; để riêng trường bằng chứng worker là chưa có |
| Xem cấu hình hai slot như bằng chứng có chồng lấp | Hai attempt vẫn có thể nối tiếp hoàn toàn | Đối chiếu cặp mốc bắt đầu–kết thúc theo danh tính; chỉ ghi chồng lấp logic khi vết đã cho thể hiện điều đó |
| Đánh dấu xong ngay khi có kết quả nghiệp vụ | Bỏ qua thời gian logic attempt còn dọn dẹp và phần tồn đọng | Giữ attempt active đến mốc kết thúc; ghi cleanup ở cột riêng, như R01 mốc 5 và E3 |
| Dùng “đọc chưa có kết quả” để cho mọi attempt quyền công bố | Một lần đọc cũ không ngăn được kết quả trùng | Đặt quyết định công bố có điều kiện tại điểm phân xử chung; D01 chỉ chấp nhận một kết quả có hiệu lực |
| B dọn mọi tài nguyên liên quan J1 sau khi không được công bố | Nhầm phạm vi job với quyền sở hữu của attempt, có thể xóa kết quả của A | Chỉ liệt kê TB là tài nguyên B được giải phóng; giữ kết quả đã có hiệu lực và tài nguyên không thuộc B |
| Ghi “cleanup sạch” khi chỉ bắt được ngoại lệ hoặc tổng số tài nguyên không đổi | Có thể còn T1 hoặc đã xóa nhầm X0; log không phải hậu điều kiện | Đối chiếu từng danh tính, chủ sở hữu và kết cục; T1 tồn đọng phải là `NEEDS_REVIEW`, không phải `CLEAN` |
| Chuyển job đã công bố về chưa xử lý khi cleanup báo lỗi | Làm sai lịch sử nghiệp vụ và có nguy cơ tính thêm hiệu ứng | Giữ `SUCCEEDED` cùng tham chiếu kết quả; bổ sung nguyên nhân cleanup, không ghi lùi trạng thái |

## Bài thực hành

Cả bốn bài chỉ yêu cầu suy luận trên dữ liệu tổng hợp hữu hạn. Mỗi bài là một ca độc lập; không chạy tác vụ, không tạo ngoại lệ thực và không thay đổi tài nguyên nào.

### Bài 1. Đếm đúng chủ thể và khoảng active

**Đầu vào:** Ca P1 có hai job JP=7 và JQ=13, mỗi job có một attempt riêng. Vết gồm: (1) AP bắt đầu; (2) AQ bắt đầu; (3) AQ công bố 13, giải phóng TQ và kết thúc; (4) AP công bố 7, giải phóng TP và kết thúc. Tài nguyên tạm của mỗi attempt được tạo ở mốc bắt đầu. Không có sự kiện khác và cả hai kết quả được giữ.

**Đầu ra:** Ghi active sau từng mốc, số job thành công, số attempt, tổng kết quả, active cao nhất và một câu nêu giới hạn kết luận về worker thực.

### Bài 2. Ngoại lệ trước công bố và phạm vi sở hữu

**Đầu vào:** Ca P2 có job J-P chưa công bố, attempt A-P đã tạo T-P của mình. `ReportFormatError` được giả định xuất hiện trước công bố; phần thay đổi chưa công bố bị từ bỏ và T-P được giải phóng. Kết quả lưu trữ F0=11 thuộc job khác đã có trước ca và được giữ nguyên.

**Đầu ra:** Lập một dòng trạng thái J-P và hai dòng kiểm kê T-P, F0. Nêu kết luận cleanup của A-P và đối chiếu I4, I5, I6; không gộp F0 vào kết quả của J-P.

### Bài 3. Một job, hai attempt và bản ghi mâu thuẫn

**Đầu vào:** Trong ca P3, khóa K-P và nội dung đã chốt (4, 6), V-P, FMT-P tham chiếu J-P. Hai attempt A và B có ứng viên 10, sở hữu TA và TB. A công bố được chấp nhận; B nhận kết quả “đã có kết quả phù hợp”; TA và TB đều đã giải phóng. Một bản nháp báo cáo lại ghi “hai job thành công, tổng 20, vì hai attempt đã kết thúc”.

**Đầu ra:** Sửa bản nháp thành kết luận đúng về job, attempt, số kết quả có hiệu lực và tổng. Giải thích vì sao B không làm job thất bại; nêu cách phân loại một yêu cầu mới cùng K-P nhưng đổi nội dung thành (4, 7).

### Bài 4. Phiếu nghiệm thu tách nghiệp vụ, cleanup và worker

**Đầu vào:** Ca P4 có đúng hai job U=9 và V=6, mỗi job có một attempt AU, AV. Vết: (1) AU bắt đầu và tạo TU; (2) AV bắt đầu và tạo TV; (3) AU công bố FU=9 rồi ghi `TempReleaseError`, TU còn tồn đọng; (4) AU kết thúc; (5) AV công bố FV=6, giải phóng TV rồi kết thúc. X0 thuộc phạm vi khác có trước ca và được giữ nguyên. Không có dữ kiện về vòng đời hoặc tài nguyên thuộc worker.

**Đầu ra:** Viết phiếu gồm active sau từng mốc; trạng thái từng job, kết quả và cleanup; kiểm kê TU, TV, FU, FV, X0; kết luận riêng cho nghiệp vụ, tiêu chí sạch và vòng đời worker. Nêu ba lựa chọn thiết kế cần giữ để không che lấp lỗi cleanup. Không đề xuất thao tác trên hệ thống thực.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** Active lần lượt là 1, 2, 1, 0; có hai job thành công, hai attempt, tổng 20 và active cao nhất là 2. AP và AQ có khoảng logic chồng lấp vì AQ bắt đầu trước AP kết thúc. Đây chỉ là tính nhất quán của P1, không chứng minh worker thực đã sẵn sàng, xử lý đồng thời hoặc kết thúc sạch.
2. **Bài 2:** J-P là `FAILED`, không có kết quả có hiệu lực; T-P thuộc A-P đã giải phóng; F0 thuộc job khác được giữ nguyên. Cleanup của A-P là `CLEAN` trong ca. I4 phù hợp vì thất bại trước công bố không để lại kết quả chính thức; I5 phù hợp vì không dọn F0; I6 phù hợp vì T-P có kết cục đã giải phóng. F0 không phải tài nguyên tạm cần làm biến mất.
3. **Bài 3:** Có một job J-P, hai attempt và một kết quả có hiệu lực 10, nên tổng là 10. B không được công bố không phải thất bại nghiệp vụ của J-P vì kết quả phù hợp đã tồn tại; B chỉ kết thúc mà không thêm hiệu ứng. Yêu cầu cùng K-P nhưng nội dung (4, 7) là mâu thuẫn, không phải gửi lại hợp lệ hoặc một kết quả 10 có thể tái sử dụng, vì nội dung đã thay đổi.
4. **Bài 4:** Active sau năm mốc là 1, 2, 2, 1, 0; AU vẫn active ở mốc 3 vì chưa kết thúc. U và V đều `SUCCEEDED`, lần lượt có FU=9 và FV=6; tổng 15, mỗi job một kết quả. Cleanup của AU là `NEEDS_REVIEW`, của AV là `CLEAN`. TU thuộc AU còn tồn đọng, TV thuộc AV đã giải phóng, FU và FV là kết quả được giữ, X0 ngoài phạm vi được giữ nguyên. Nghiệp vụ phù hợp vết; tiêu chí sạch không đạt; vòng đời worker chưa có bằng chứng, không được coi là đã đạt hoặc đã thất bại. Ba lựa chọn cần giữ: công bố và trạng thái nghiệp vụ nhất quán theo giả định giao dịch; kiểm kê theo chủ sở hữu để không xóa FU hoặc X0; ghi cleanup độc lập để giữ lỗi và không tính lại nghiệp vụ U. Những lựa chọn này giải thích được cả kết quả đã có lẫn tài nguyên còn tồn đọng.

</details>

## Câu hỏi tự kiểm tra

1. Ở mốc 5 của R01, vì sao active vẫn bằng 2 dù J2 đã thành công?
2. Nếu ở mốc 6 của D01, B xóa kết quả của A để dọn “mọi thứ liên quan J1”, bất biến nào bị vi phạm?
3. Nếu E2 ghi nhận đúng ngoại lệ nhưng T1 vẫn còn mà không được nêu trong sổ, kết luận nào bị thiếu?
4. Nếu một báo cáo chỉ đưa ra kết quả 100, có chứng minh được đồng thời hoặc tính duy nhất theo job không?
5. Nếu J1 đã công bố kết quả rồi cleanup thất bại, có được chuyển sang “chưa từng xử lý” không?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. A2 chưa kết thúc phần giải phóng tài nguyên, nên vẫn nằm trong khoảng active. Thành công nghiệp vụ và kết thúc attempt là hai mốc khác nhau.
2. Vi phạm I5 và làm hỏng điều kiện giữ kết quả chính thức của I4. B chỉ sở hữu TB; tham chiếu cùng J1 không cấp quyền xóa kết quả của A.
3. Thiếu bằng chứng I6 và không được kết luận sạch. Sổ phải nêu T1 còn tồn đọng cùng chủ sở hữu và kết cục cleanup chưa đạt, thay vì chỉ giữ thông báo ngoại lệ.
4. Không; cùng tổng có thể che mất job, thêm kết quả trùng hoặc đến từ một đường chạy đồng bộ. Cần danh tính job, kết quả từng job và quan hệ giữa các mốc để xét tính duy nhất hoặc chồng lấp.
5. Không theo hợp đồng đã chọn; cần giữ sự thật kết quả đã có hiệu lực và lỗi cleanup còn tồn tại. Chuyển về “chưa từng xử lý” làm sai lịch sử và có thể dẫn tới hiệu ứng nghiệp vụ lặp.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ hồ sơ là phân tích tĩnh của ứng dụng hư cấu; không gọi đó là kết quả chạy worker thực.
- [ ] Mỗi yêu cầu trong ca có khóa, nội dung và phiên bản được chốt; quy tắc cùng khóa khác nội dung đã nêu rõ.
- [ ] Mỗi job, attempt và tài nguyên có danh tính riêng để không đếm nhầm số lần xử lý thành số job.
- [ ] Quyết định công bố có điều kiện và giả định miền giao dịch được ghi rõ; không suy ra giao dịch bao trùm kho độc lập.
- [ ] Đối chiếu kết quả theo từng job và số kết quả có hiệu lực trước khi tính tổng.
- [ ] Tính active đến khi attempt kết thúc, bao gồm phần dọn dẹp, và đối chiếu giới hạn hữu hạn của chính ca.
- [ ] Nhánh ngoại lệ trước công bố không để lại kết quả thành công một phần trong mô hình.
- [ ] Nhánh cleanup sau công bố giữ kết quả nghiệp vụ và ghi tồn đọng, không đánh dấu `CLEAN` khi còn tài nguyên tạm.
- [ ] Đối chiếu danh tính và chủ sở hữu của tài nguyên đã giải phóng; kết quả cuối và tài nguyên ngoài phạm vi được giữ.
- [ ] Tách nhận xét về cleanup attempt khỏi tài nguyên và kết thúc worker; phần chưa có dữ kiện được ghi là chưa có bằng chứng.
- [ ] Đánh giá từng ca độc lập, không cộng kết quả R01, D01 và các nhánh ngoại lệ để tạo một tổng chung.

## Ghi nhớ

Kỹ năng cốt lõi của bài là viết được một hợp đồng rõ, theo dõi đúng từng chủ thể và chỉ kết luận tới mức bằng chứng cho phép. Eager, gọi đồng bộ, vết tĩnh và worker thực đều có vai trò khác nhau. Nhầm lẫn chúng sẽ làm một đồ án có phép tính đúng nhưng vẫn thiếu căn cứ về tính đúng đồng thời và dọn dẹp.

## Tài liệu tham khảo

- [Celery: Testing with Celery](https://docs.celeryq.dev/en/stable/userguide/testing.html): Tra cứu khác biệt giữa eager và worker, phạm vi fixture worker chạy trong luồng riêng và các API kiểm thử không tương thích; chỉ dùng để phân biệt khái niệm trong bài.
- [Celery: Workers Guide, Worker Shutdown](https://docs.celeryq.dev/en/stable/userguide/workers.html#worker-shutdown): Tra cứu ý nghĩa warm shutdown và sự phụ thuộc vào phiên bản, pool khi diễn giải vòng đời worker, không coi tác vụ trả về là bằng chứng worker đã kết thúc.
- [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): Tra cứu idempotency, acknowledgment và mục States để phân biệt trạng thái thư viện với hợp đồng nghiệp vụ.
- [Python: Defining Clean-up Actions](https://docs.python.org/3/tutorial/errors.html#defining-clean-up-actions): Tra cứu hành vi của `finally` khi luồng điều khiển rời cấu trúc xử lý ngoại lệ.
- [Python: contextlib.ExitStack](https://docs.python.org/3/library/contextlib.html#contextlib.ExitStack): Tra cứu quản lý kết thúc theo phạm vi và thứ tự ngược của các callback đã đăng ký, không suy diễn thành bảo đảm xóa tài nguyên bên ngoài.
- [PostgreSQL: Unique Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-UNIQUE-CONSTRAINTS) và [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): Tra cứu tính duy nhất của khóa và bảo đảm mức cô lập; hai cơ chế cần được đối chiếu riêng với bất biến ứng dụng.
