# Diễn tập khôi phục dữ liệu và worker, đối chiếu tính đúng, thời gian phục hồi và mất dữ liệu

> **Trọng tâm bài học:** đối chiếu ảnh dữ liệu, sổ chấp nhận và biên nhận để xác định trạng thái nghiệp vụ đúng của một ca khôi phục bàn giấy. **Nguyên tắc cốt lõi:** chỉ kết luận phục hồi khi từng khóa và từng nhóm khớp bằng chứng; đánh giá riêng thời gian phục hồi, khoảng lùi điểm dữ liệu và số bản ghi thực sự còn thiếu.

## Mục tiêu học tập

- Phân biệt dữ liệu nguồn, ý định xử lý nền, bằng chứng hiệu ứng đã hoàn thành và trạng thái vận chuyển thông điệp.
- Giải thích vì sao đối soát cần khóa nghiệp vụ ổn định, biên nhận bền vững và tính nguyên tử, thay vì chỉ gọi lại mọi tác vụ.
- Tách mục tiêu RTO/RPO khỏi thời gian và lượng dữ liệu mất quan sát được trong một ca cụ thể.
- Tính thời gian phục hồi và khoảng lùi từ đúng mốc bao phủ, không cộng trùng các nhánh chuẩn bị song song.
- Kiểm chứng tập phiếu, khóa, nội dung và điểm từng nhóm trên bảng nhỏ; lập biên bản nêu rõ ngoại lệ và giới hạn bằng chứng.

## Mục đích của buổi diễn tập

Trong đồ án ứng dụng Python, một API trả lời được không đồng nghĩa với việc ứng dụng đã khôi phục đúng. Cơ sở dữ liệu có thể thiếu những yêu cầu đã được chấp nhận; worker có thể nhận lại công việc đã làm; một hàng đợi rỗng cũng có thể do mất thông điệp chứ không phải hoàn thành công việc.

Bài này đặt người học vào vai nhóm sở hữu một ứng dụng Python giả định. Nhiệm vụ là đọc các bảng nhỏ được cung cấp, lập phương án khôi phục **trên giấy**, xác định trạng thái nghiệp vụ kỳ vọng và tính các khoảng thời gian. Kết quả là một biên bản có thể kiểm tra bằng tay, không phải một lần phục hồi hệ thống thật.

**Giới hạn bắt buộc:** chỉ dùng dữ kiện tổng hợp trong bài. Không kết nối cơ sở dữ liệu, dịch vụ, broker, máy chủ hay tài khoản nào; không chạy worker, lệnh phục hồi, tác vụ, mã kiểm thử hoặc trình cài đặt; không sửa hay xóa dữ liệu; không tạo sự cố. Từ “khôi phục”, “xử lý”, “ghi nhận” ở các phần tình huống đều chỉ một chuyển trạng thái giả định trên phiếu bài làm. Các thời điểm là dữ kiện kịch bản, không phải kết quả đo một hệ thống đang hoạt động.

## 1. Khôi phục phải được định nghĩa ở mức nghiệp vụ

### 1.1. Bốn trạng thái dễ bị đánh đồng

| Dấu hiệu | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Tiến trình web đã sẵn sàng | Thành phần web có thể nhận yêu cầu theo mô hình | Dữ liệu đầy đủ, worker đúng phiên bản, nghiệp vụ hoàn tất |
| Cơ sở dữ liệu mở được | Có một trạng thái dữ liệu để xem xét | Trạng thái đó đạt điểm phục hồi, không thiếu bản ghi |
| Thông điệp đã phát vào broker | Có bằng chứng vận chuyển tại một thời điểm | Hiệu ứng nghiệp vụ đã commit |
| Có biên nhận nghiệp vụ hợp lệ | Hiệu ứng gắn với khóa đó đã commit cùng biên nhận trong mô hình thiết kế | Mọi yêu cầu khác cũng đã được xử lý |

Vì vậy phải chốt “xong” trước khi tính thời gian. Trong bài này, khôi phục đầy đủ nghĩa là:

1. Toàn bộ yêu cầu đã được chấp nhận trong tập dữ kiện đều hiện diện đúng nội dung.
2. Mỗi yêu cầu hợp lệ có đúng một hiệu ứng cộng điểm và một biên nhận tương ứng.
3. Không có điểm cộng từ yêu cầu không có nguồn hợp lệ.
4. API và worker được mô hình hóa là tương thích với cùng phiên bản dữ liệu; toàn bộ sai khác đã có kết luận.
5. Các điều kiện trên đã được đối chiếu, và người phụ trách giả định chấp nhận kết quả.

Đây là tiêu chí của ca học tập, không phải mặc định cho mọi dịch vụ. Một hệ thống chỉ cần chế độ đọc có thể có mốc phục hồi khác; một hệ thống cho phép backlog có thể không cần xử lý hết backlog trước mốc đó. Không được đổi tiêu chí sau khi thấy số đo không đẹp.

### 1.2. RTO, RPO và kết quả thực tế

Theo [AWS Well-Architected: Availability and recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html), RTO là giới hạn chấp nhận được của thời gian gián đoạn đến khi khôi phục dịch vụ; RPO là giới hạn chấp nhận được của khoảng dữ liệu từ điểm phục hồi đến lúc gián đoạn. Cả hai là mục tiêu do tổ chức đặt ra.

Quy ước cho bài này:

```text
T0       = thời điểm bắt đầu gián đoạn nghiệp vụ
Tready   = thời điểm đủ tiêu chí khôi phục đầy đủ
Tcover   = mốc dữ liệu được bằng chứng phục hồi xác nhận bao phủ

Thời gian phục hồi của ca = Tready - T0
Khoảng lùi điểm dữ liệu   = T0 - Tcover

Đạt mục tiêu thời gian khi thời gian phục hồi của ca <= RTO mục tiêu.
Đạt mục tiêu điểm dữ liệu khi khoảng lùi được xác nhận <= RPO mục tiêu.
```

Các công thức trên là quy ước đo của tình huống. Khoảng lùi là số đo theo thời gian, không tự biến thành số bản ghi mất. Cần đối chiếu tập yêu cầu để đếm bản ghi thiếu, tập hiệu ứng để đếm việc chưa hoàn thành và tổng điểm để đo tác động nghiệp vụ.

Ví dụ, trong một cửa sổ 90 giây có thể không có yêu cầu nào, hoặc có nhiều yêu cầu. Một yêu cầu còn tồn tại nhưng đang chờ worker cũng không phải là một yêu cầu bị mất.

## 2. Mô hình ứng dụng Python dùng trong bài

### 2.1. Ứng dụng giả định và phạm vi dữ liệu

Ứng dụng **Lớp Điểm Mẫu** do nhóm đồ án giả định sở hữu. Một API Python tiếp nhận phiếu cộng điểm học tập cho ba nhóm giả: A, B và C. Worker Python xử lý phiếu ở nền. Điểm là đơn vị học tập nguyên, không có giá trị tiền tệ, không gắn với người thật.

Sơ đồ chỉ biểu diễn quan hệ thiết kế, không phải các dịch vụ cần dựng lên:

```mermaid
flowchart LR
    A["Phiếu đã chấp nhận"] --> B["CSDL: requests và outbox"]
    B --> C["Thông điệp Q có thể lặp hoặc thiếu"]
    C --> D["Worker trong mô hình thiết kế"]
    D --> E["CSDL: balances và receipts"]
    B --> F["Đối soát trên giấy theo khóa"]
    E --> F
    J["Sổ chấp nhận J độc lập được cấp"] --> F
    F --> G["Biên bản bất biến và ngoại lệ"]
```

- API ghi một phiếu vào `requests` và ý định phát sự kiện vào `outbox` trong cùng giao dịch.
- Mỗi phiếu có đúng một hiệu ứng hợp lệ: cộng số điểm của phiếu cho đúng nhóm.
- Worker ghi hiệu ứng, biên nhận trong `receipts` và trạng thái hoàn tất của phiếu trong cùng giao dịch cơ sở dữ liệu.
- Không có email, thanh toán, tệp bên ngoài, webhook hay hiệu ứng nào ở hệ thống khác.
- Tất cả yêu cầu mới sau mốc gián đoạn bị loại khỏi phạm vi đề. Không có hai bên cùng ghi ở hai lịch sử dữ liệu khác nhau trong mô hình.

Những giả định này làm cho bài có lời giải xác định. Nếu có hiệu ứng bên ngoài hoặc nhiều nguồn cùng ghi, chỉ nhìn biên nhận trong cơ sở dữ liệu đã lùi thời gian là không đủ để quyết định làm lại.

### 2.2. Những đối tượng cần phân biệt

| Đối tượng khái niệm | Vai trò | Không dùng thay cho |
|---|---|---|
| `requests` | Phiếu nghiệp vụ đã được chấp nhận, chứa nhóm, điểm, phiên bản và khóa | Biên nhận đã cộng điểm |
| `outbox` | Ý định cần chuyển đến worker; cùng giao dịch với phiếu | Nguồn bằng chứng hiệu ứng đã hoàn thành |
| `balances` | Số điểm hiện tại của từng nhóm | Lịch sử đầy đủ từng phiếu |
| `receipts` | Biên nhận bền vững của từng hiệu ứng đã commit | Kết quả hiển thị tạm thời của tiến trình worker |
| Sổ J | Tập phiếu commit được cung cấp độc lập với ảnh CSDL phục hồi | Log văn bản tùy ý hoặc bản sao hàng đợi |
| Bảng thông điệp Q | Những lần giao thông điệp còn được quan sát | Toàn bộ các yêu cầu phải tồn tại |
| Nhật ký đối soát | Dữ kiện đầu vào, quyết định và bằng chứng cho từng khóa | Một bộ nhớ RAM “đã thấy” |

Ý tưởng outbox giải quyết khoảng hở khi vừa ghi dữ liệu vừa cần phát thông điệp, nhưng bên tiêu thụ vẫn phải chịu được thông điệp lặp. Đây là hai điểm được mô tả trong [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Trong bài, cột `published` chỉ có nghĩa đã phát thông điệp theo ảnh được cấp. Nó không có nghĩa `DONE`. Ngược lại, mất thông điệp Q không xóa đi nghĩa vụ xử lý một phiếu hợp lệ còn nằm trong nguồn dữ liệu đáng tin.

### 2.3. Khả năng tái lập môi trường là bằng chứng riêng

Một bản dữ liệu có thể đúng nhưng chưa dùng được với bản phát hành Python khác schema hoặc khác cách tính điểm. Hồ sơ bàn giấy vì thế ghi cả mã bản phát hành, phiên bản schema, định dạng sự kiện và dấu nhận dạng bộ phụ thuộc đã khóa. Không cần cài hay chạy các thành phần đó trong bài.

Kịch bản đã cấp các nhãn tương thích: `app-r7`, `schema-3`, `event-v1`, `deps-d7`. Web và worker đều dùng bộ nhãn này. Các nhãn chỉ là dữ kiện tổng hợp, không phải tên gói cần tìm hoặc một lời bảo đảm tương thích cho phần mềm thật. Không có yêu cầu thay đổi schema trong ca này.

## 3. Hồ sơ dữ kiện của một ca duy nhất

### 3.1. Mục tiêu và đồng hồ

Mã ca: **TABLETOP-PY-021**. Mọi giờ bên dưới thuộc cùng ngày giả định **2030-04-16**, cùng múi giờ **UTC**, chính xác đến giây theo đề.

| Dữ kiện | Giá trị |
|---|---|
| Bắt đầu gián đoạn nghiệp vụ `T0` | 10:00:00 |
| Mục tiêu RTO | 30 phút |
| Mục tiêu RPO cho nguồn phiếu đã chấp nhận | 2 phút |
| Bộ nhãn tương thích | `app-r7 / schema-3 / event-v1 / deps-d7` |
| Phạm vi nhóm | A, B, C |
| Số điểm nền trước toàn bộ phiếu R01–R05 | A = 100; B = 50; C = 0 |

Số điểm nền là một phần trạng thái đã được xác nhận trong đề, không cần tái dựng lịch sử trước đó. Chỉ có năm phiếu R01–R05 được chấp nhận từ sau nền đến trước `T0`. Đặc biệt, không có phiếu commit trong khoảng sau 09:59:55 đến trước 10:00:00. Giả định cuối này giúp phân biệt khoảng chưa được một nguồn bao phủ với dữ liệu thực sự bị mất.

### 3.2. Các ứng viên điểm dữ liệu

Các nhãn P0, P1, P2 là hồ sơ tổng hợp đã cấp, không phải tên file thật. “Bao phủ” nghĩa là có căn cứ về trạng thái commit đến mốc đó, không phải thời điểm công cụ báo hoàn tất việc tạo bản sao.

| Hồ sơ | Mốc dữ liệu được xác nhận bao phủ | Giờ hoàn tất tạo hồ sơ | Bằng chứng được cấp |
|---|---|---|---|
| P0 | 09:56:00 | 09:57:00 | Ảnh nhất quán, nhãn tương thích đầy đủ |
| P1 | 09:58:30 | 09:59:00 | Bản nền và chuỗi WAL liên tục đến điểm đích; manifest, đối chiếu toàn vẹn và nhãn tương thích đều được đề xác nhận |
| P2 | Chưa xác nhận; nhãn quảng bá ghi 09:59:45 | 09:59:55 | Thiếu chứng cứ về một đoạn liên tục và thiếu xác nhận toàn vẹn |

Không tự coi P2 dùng được vì mới nhất. Cũng không dùng giờ 09:59:00 làm mốc dữ liệu của P1.

Ở mức khái niệm, PostgreSQL PITR kết hợp bản sao nền với WAL và cần chuỗi WAL liên tục thích hợp; một bản dump logic không thay cho bản nền của cách này. Bài chỉ dùng các thuộc tính ấy để đọc hồ sơ, không hướng dẫn thao tác phục hồi. Xem [PostgreSQL 18: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/18/continuous-archiving.html).

### 3.3. Ảnh CSDL được cấp tại điểm P1

Đây là toàn bộ phần dữ liệu liên quan của ảnh **S-P1**, ở mốc 09:58:30. Không phải truy vấn cần chạy.

**Số điểm:**

| Nhóm | Điểm trong S-P1 |
|---|---:|
| A | 110 |
| B | 70 |
| C | 0 |

**Phiếu và ý định xử lý:**

| Phiếu | Sự kiện | Khóa hiệu ứng | Nhóm | Điểm cộng | Phiên bản | Trạng thái phiếu | Outbox |
|---|---|---|---|---:|---|---|---|
| R01 | E01 | K01 | A | 10 | v1 | DONE | published |
| R02 | E02 | K02 | B | 20 | v1 | DONE | published |
| R03 | E03 | K03 | A | 15 | v1 | PENDING | published |

**Biên nhận bền vững:**

| Khóa | Phiếu | Nội dung chuẩn | Hiệu ứng đã commit lúc |
|---|---|---|---|
| K01 | R01 | `A\|10\|v1` | 09:54:30 |
| K02 | R02 | `B\|20\|v1` | 09:58:00 |

Ký hiệu nội dung chuẩn là chuỗi minh họa dễ so sánh bằng mắt, không phải giá trị băm đã được tính. Trong bài, chuỗi này cùng ánh xạ phiếu–sự kiện–khóa đủ để nhận ra nội dung trùng hoặc xung đột. R04, R05 và các biên nhận của chúng không có trong S-P1.

### 3.4. Sổ chấp nhận J được cấp độc lập

Sổ J có dãy thứ tự liên tục 1–5, giữ nguyên nội dung các phiếu đã commit. Đề xác nhận nguồn này độc lập với ảnh S-P1 và còn đọc được trong hồ sơ bàn giấy; nó không được suy ra từ thông điệp Q hay từ một dòng log thành công.

| Thứ tự J | Commit phiếu | Phiếu | Sự kiện | Khóa | Nội dung chuẩn |
|---:|---|---|---|---|---|
| 1 | 09:54:00 | R01 | E01 | K01 | `A\|10\|v1` |
| 2 | 09:56:30 | R02 | E02 | K02 | `B\|20\|v1` |
| 3 | 09:58:20 | R03 | E03 | K03 | `A\|15\|v1` |
| 4 | 09:59:10 | R04 | E04 | K04 | `C\|5\|v1` |
| 5 | 09:59:50 | R05 | E05 | K05 | `B\|12\|v1` |

Mốc liên tục đã được xác nhận của J là **09:59:55**, không phải giờ commit của dòng cuối. Đề đã cho đầy đủ tập commit trước `T0`; không cần tìm sổ nào khác.

Trong kiến trúc thật, việc có một sổ độc lập, đầy đủ, giữ được payload và bằng chứng commit là một yêu cầu phải chứng minh. Outbox nằm cùng cơ sở dữ liệu bị lùi thời gian không tự tạo ra nguồn độc lập như J. Đây là giả định riêng của đề, không phải tính năng mặc định của PostgreSQL hay Celery.

### 3.5. Quan sát worker và các lần giao thông điệp

Sổ quan sát trước gián đoạn còn ghi: hiệu ứng K04 đã commit lúc 09:59:40 trên lịch sử CSDL trước gián đoạn; K03 và K05 chưa có hiệu ứng commit trước `T0`. Quan sát này dùng để so sánh lịch sử cũ với ảnh phục hồi. Nó không phải biên nhận còn tồn tại trong S-P1.

Ảnh thông điệp **Q** được cấp có sáu lần giao sau:

| Lần giao | Sự kiện | Phiếu | Khóa | Nội dung chuẩn |
|---|---|---|---|---|
| M01 | E01 | R01 | K01 | `A\|10\|v1` |
| M03a | E03 | R03 | K03 | `A\|15\|v1` |
| M03b | E03 | R03 | K03 | `A\|15\|v1` |
| M04 | E04 | R04 | K04 | `C\|5\|v1` |
| M05 | E05 | R05 | K05 | `B\|12\|v1` |
| MX | EX | RX | KX | `A\|99\|v1` |

Q không có E02 dù R02 hợp lệ. Q lại có EX mà sổ J không có. Do đó không thể lấy tập thông điệp làm danh sách phiếu đã chấp nhận. M03a và M03b là hai lần giao của cùng một hiệu ứng, không phải hai phiếu khác nhau.

Không cần giả định thứ tự giao Q là thứ tự commit. Các phép cộng trong ca này độc lập, nhưng điều đó không cho phép áp dụng cùng kết luận cho chuỗi như tạo–sửa–hủy. Với nghiệp vụ phụ thuộc thứ tự, cần thêm phiên bản thực thể và quan hệ trước–sau.

### 3.6. Dòng thời gian diễn tập được cấp

| Giờ UTC | Sự kiện giả định trên phiếu diễn tập |
|---|---|
| 10:00:00 | Bắt đầu gián đoạn nghiệp vụ |
| 10:02:00 | Nhóm nhận biết gián đoạn |
| 10:06:00 | Hoàn tất chọn hồ sơ P1 và xác lập ranh giới ca |
| 10:10:00 | Thành phần worker được đánh dấu sẵn sàng về phiên bản; chưa đủ điều kiện xử lý nghiệp vụ |
| 10:14:00 | Ảnh S-P1 được đánh dấu sẵn sàng để đối chiếu |
| 10:18:00 | Hoàn tất mô phỏng đối soát và các hiệu ứng hợp lệ còn thiếu |
| 10:22:00 | Hoàn tất đối chiếu toàn bộ bất biến và hồ sơ ngoại lệ |
| 10:25:00 | Người phụ trách giả định chấp nhận đủ tiêu chí khôi phục |

Hai nhánh chuẩn bị worker và dữ liệu chồng lấn sau 10:06. Không cộng các khoảng chồng lấn như thể chúng diễn ra nối tiếp.

## 4. Bài làm: quyết định trước, xem lời giải sau

Chỉ dùng các bảng ở mục 3, lập một phiếu gồm các phần sau:

1. Chọn hoặc loại từng hồ sơ P0, P1, P2. Ghi mốc dữ liệu dùng trong phép tính, không chỉ ghi tên hồ sơ.
2. Liệt kê phiếu thiếu trong S-P1 so với J; liệt kê phiếu còn đủ nhưng chưa hoàn tất. Hai danh sách có giống nhau không?
3. Phân loại từng dòng Q: đã có hiệu ứng, cần hiệu ứng, trùng lần giao, hay không có nguồn hợp lệ.
4. Đề xuất trạng thái cuối của ba nhóm điểm, năm phiếu và tập biên nhận. Viết phép cộng, không chỉ ghi tổng.
5. Giải thích bằng một bảng chuyển trạng thái vì sao xem lại cùng tập dữ kiện lần hai không cộng thêm điểm.
6. Tính thời gian phục hồi theo tiêu chí đã chốt, khoảng lùi điểm dữ liệu P1, khoảng chưa được mốc J bao phủ, số phiếu thiếu trước và sau đối soát.
7. Kết luận điều gì được chứng minh bởi diễn tập bàn giấy và điều gì vẫn chưa được chứng minh về hệ thống thật.

Không dùng số lượng thông điệp để thay cho số lượng công việc nghiệp vụ. Không lấy giờ phát hiện làm đầu đồng hồ nếu tiêu chí quy định bắt đầu ở lúc gián đoạn.

## 5. Tự đối chiếu: chọn điểm dữ liệu và tái lập ý định

### 5.1. Quyết định chọn hồ sơ

| Hồ sơ | Phép tính khoảng lùi | Kết luận cho mục tiêu 2 phút |
|---|---|---|
| P0 | 10:00:00 − 09:56:00 = 4 phút | Bằng chứng hợp lệ nhưng không đạt RPO mục tiêu |
| P1 | 10:00:00 − 09:58:30 = 1 phút 30 giây | Đạt mục tiêu theo hồ sơ được cấp; được chọn |
| P2 | Không có mốc bao phủ đáng tin để tính | Chưa đủ bằng chứng; không được tuyên bố đạt |

Không suy ra P2 chắc chắn hỏng. Kết luận đúng là “chưa đủ bằng chứng để dùng làm căn cứ”. Cũng không suy ra P1 chắc chắn dùng được trong thực tế chỉ từ bảng này; bài đã cung cấp các điều kiện đó như tiền đề học tập.

### 5.2. Hai tập sai khác khác nhau

Tập phiếu trong J là `{R01, R02, R03, R04, R05}`. Tập phiếu trong S-P1 là `{R01, R02, R03}`. Vì vậy:

- Phiếu thiếu trong ảnh phục hồi: `{R04, R05}`, gồm 2 phiếu, tổng 17 điểm dự kiến.
- Phiếu đã có trong ảnh nhưng chưa có hiệu ứng: `{R03}`, gồm 1 phiếu, 15 điểm.
- Khóa hợp lệ chưa có biên nhận trong ảnh: `{K03, K04, K05}`, gồm 3 hiệu ứng, tổng 32 điểm.

R03 không phải dữ liệu yêu cầu bị mất. R04 từng hoàn tất trong lịch sử cũ nhưng hiệu ứng cùng biên nhận của nó đều nằm sau điểm P1, nên không xuất hiện trong ảnh đang xét. R05 là ý định đã được chấp nhận nhưng chưa hoàn thành trước gián đoạn.

Bước tái lập ý định trên giấy bổ sung R04/R05 cùng outbox tương ứng từ J, với nguyên khóa và nội dung, ở trạng thái chờ hiệu ứng. Nó **chưa cộng điểm**. R01–R03 không tạo thêm phiếu thứ hai. R03 không bị bỏ sót chỉ vì outbox của nó ghi `published`.

### 5.3. Ma trận đối soát theo khóa

| Khóa | Nguồn J | Trong S-P1 | Biên nhận trong S-P1 | Quyết định trên giấy |
|---|---|---|---|---|
| K01 | Có, R01, nội dung khớp | Phiếu DONE | Có, khớp | Giữ nguyên; M01 không làm lại hiệu ứng |
| K02 | Có, R02, nội dung khớp | Phiếu DONE | Có, khớp | Giữ nguyên dù Q không có E02 |
| K03 | Có, R03, nội dung khớp | Phiếu PENDING | Chưa có | Một hiệu ứng +15 cho A; lần giao còn lại không cộng thêm |
| K04 | Có, R04 | Thiếu phiếu | Chưa có | Tái lập ý định; một hiệu ứng +5 cho C trong ảnh mô hình |
| K05 | Có, R05 | Thiếu phiếu | Chưa có | Tái lập ý định; một hiệu ứng +12 cho B trong ảnh mô hình |
| KX | Không có | Không có | Không có | Giữ ở danh sách ngoại lệ; không tạo phiếu RX và không cộng 99 |

Việc coi K04 là hiệu ứng còn thiếu chỉ an toàn ở đây vì đề giới hạn toàn bộ hiệu ứng trong cùng CSDL với biên nhận. Không có tác động nào bên ngoài cần được bảo toàn theo lịch sử cũ. Không dùng quan sát “đã từng chạy” để giữ nguyên số điểm C = 0, vì trạng thái đích hiện tại thực sự chưa có phần cộng đó.

## 6. Đối soát idempotent phải bền vững như thế nào?

### 6.1. Khóa nghiệp vụ, không phải khóa của lần chạy

Trong ca này, K01–K05 đại diện cho bộ khóa khái niệm `(phạm vi ứng dụng, mã phiếu, loại hiệu ứng)`. Mỗi phiếu chỉ có một hiệu ứng `cong-diem`. Phiên bản v1 được lưu cùng nội dung để xác thực; không được đổi phiên bản nhằm biến một lần thử lại thành một hiệu ứng mới.

Các điều kiện thiết kế được yêu cầu:

- Khóa bắt buộc có giá trị, ổn định qua các lần giao, lần worker khởi động lại và lần đối soát lại.
- Mỗi khóa chỉ có một biên nhận thành công, do ràng buộc bền vững trong CSDL bảo vệ.
- Cùng khóa phải ánh xạ đến cùng phiếu, nhóm, số điểm và phiên bản. Khác nội dung là xung đột, không phải một bản lặp vô hại.
- Biên nhận giữ nội dung chuẩn và tham chiếu hiệu ứng để có thể đối chiếu, không chỉ một cờ `seen`.

Mã M03a/M03b là mã lần giao, không dùng làm khóa hiệu ứng. Tương tự, mã phiên đối soát chỉ giúp truy vết; mỗi phiên mới không được cấp lại khóa nghiệp vụ mới.

Trong PostgreSQL, ràng buộc duy nhất có thể áp dụng lên một cột hoặc tổ hợp cột; giá trị rỗng cần được kiểm soát riêng. Vì thế thiết kế ở đây yêu cầu khóa không rỗng và duy nhất, không chỉ kiểm tra “chưa tồn tại” ở phía ứng dụng. Xem [PostgreSQL 18: Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 6.2. Gộp hiệu ứng và biên nhận trong một ranh giới nguyên tử

Bảng sau là **đặc tả trạng thái**, không phải mã hay quy trình để thao tác hệ thống:

| Điều kiện đầu | Chuyển trạng thái hợp lệ | Điều không được làm |
|---|---|---|
| Không có nguồn phiếu hợp lệ | Ghi lý do ngoại lệ trong phiếu đối soát; số điểm không đổi | Tạo phiếu chỉ từ payload của Q |
| Có biên nhận, nội dung khớp | Giữ kết quả đã có | Cộng điểm lại |
| Có biên nhận, nội dung khác | Dừng quyết định cho khóa đó, báo xung đột dữ kiện | Âm thầm sửa biên nhận hoặc coi là thành công |
| Chưa có biên nhận, nguồn hợp lệ | Trong một giao dịch: dành khóa duy nhất, cộng điểm nguyên tử, ghi biên nhận và đánh dấu phiếu DONE | Commit biên nhận trước hiệu ứng hoặc commit hiệu ứng trước biên nhận |
| Kết quả commit chưa rõ với worker | Lần xem lại đọc bằng chứng bền vững của cùng khóa | Đoán thành công/thất bại từ bộ nhớ tiến trình |

Tính nguyên tử của giao dịch là “toàn bộ hoặc không có gì” đối với nhóm thay đổi. Đây là cơ sở cho việc gắn biên nhận với hiệu ứng trong bài, theo [PostgreSQL 18: Transactions](https://www.postgresql.org/docs/18/tutorial-transactions.html).

Phần “cộng điểm nguyên tử” cũng quan trọng với hai phiếu khác nhau cùng cộng cho một nhóm. Nếu hai worker cùng đọc một số dư cũ rồi ghi đè số mới, vẫn có thể mất một lần cộng dù khóa hai phiếu không trùng. Đặc tả yêu cầu các cập nhật lên cùng nhóm được tuần tự hóa phù hợp hoặc dùng phép tăng nguyên tử trong giao dịch, không phải đọc–tính–ghi thiếu bảo vệ.

Với hai lần giao cùng khóa K03, hai phía có thể đều quan sát “chưa thấy” trước khi hoàn tất. Ràng buộc duy nhất và giao dịch phải bảo đảm chỉ một phía commit hiệu ứng. Phía không giành được khóa không được giữ lại một lần cộng riêng; nó chỉ được kết luận bản lặp sau khi thấy biên nhận đã commit có nội dung khớp. Đây là lý do một tập `set` trong bộ nhớ Python hoặc phép kiểm tra trước khi ghi không đủ.

### 6.3. Phân tích các ranh giới gián đoạn bằng suy luận

Không tạo gián đoạn thật. Chỉ điền kết quả cho các vị trí trong đặc tả:

| Vị trí gián đoạn giả định | Bằng chứng còn lại theo thiết kế | Khi xét lại cùng khóa |
|---|---|---|
| Trước giao dịch hiệu ứng | Không có hiệu ứng, không có biên nhận | Vẫn là công việc hợp lệ còn thiếu |
| Khi giao dịch chưa commit | Không có phần nào của giao dịch được xem là đã commit | Không được coi bản ghi trung gian là DONE |
| Sau commit, trước xác nhận thông điệp | Cả hiệu ứng và biên nhận đã có | Nhận lại thông điệp nhưng không cộng thêm |
| Sau xác nhận thông điệp | Hiệu ứng và biên nhận đã có | Nếu còn bản giao lặp khác thì cũng không cộng thêm |

Xác nhận broker không thay cho commit nghiệp vụ. Celery có lựa chọn `acks_late` để đổi thời điểm xác nhận; tài liệu cũng lưu ý một số trường hợp tiến trình con kết thúc vẫn có thể được xác nhận. Không có một cờ cấu hình nào tự chứng minh idempotency cho phần cộng điểm. Xem [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) và phần [task_reject_on_worker_lost](https://docs.celeryq.dev/en/stable/userguide/configuration.html#task-reject-on-worker-lost).

Bài không chọn hoặc thay đổi cấu hình Celery. Lập luận tính đúng không dựa vào lời hứa mọi tác vụ lỗi chắc chắn được giao lại. Phiếu hợp lệ cùng biên nhận là căn cứ tìm việc còn thiếu, kể cả khi thông điệp ban đầu không còn.

### 6.4. Nhật ký đối soát cũng phải có khả năng tiếp tục

Nếu một thiết kế chỉ giữ danh sách “đã sửa” trong RAM, worker mất bộ nhớ là mất căn cứ tiếp tục. Hồ sơ đối soát dự kiến cần có:

| Nhóm trường | Ý nghĩa |
|---|---|
| Mã ca, phiên đối soát, nhãn ảnh dữ liệu | Xác định đang đối chiếu lịch sử nào |
| Khóa nghiệp vụ và tham chiếu J | Giữ nguồn quyết định qua nhiều lần xem xét |
| Nội dung kỳ vọng và nội dung quan sát | Nhận ra xung đột thay vì ghi đè |
| Phân loại: đủ, thiếu, trùng, xung đột, không có nguồn | Nêu lý do cho từng quyết định |
| Quyết định đề xuất và bằng chứng hoàn tất | Tách “định làm” khỏi “đã có hiệu ứng commit” |

Nhật ký này phải được lưu bền trong thiết kế ứng dụng, nhưng không thay cho biên nhận hiệu ứng. Nếu nhật ký ghi “đã xong” mà biên nhận không có, đó là sai khác cần điều tra, không phải lý do bỏ qua công việc. Một phiên đối soát bị gián đoạn có thể lập lại cùng tập quyết định từ nguồn và biên nhận; không dựa vào vị trí cuối của một vòng lặp trong bộ nhớ.

Trong buổi học, các trường trên chỉ được điền trong biên bản bàn giấy. Không ghi nhật ký vào hệ thống thật và không gắn nhãn “đã áp dụng” cho những gì mới được suy luận.

## 7. Trạng thái cuối kỳ vọng và bằng chứng tính đúng

### 7.1. Không chỉ đếm số hàng

Từ nền và toàn bộ phiếu hợp lệ:

```text
A cuối = 100 + 10 + 15 = 125
B cuối =  50 + 20 + 12 =  82
C cuối =   0 +  5      =   5

Tổng nền                      = 150
Tổng điểm của năm phiếu        = 10 + 20 + 15 + 5 + 12 = 62
Tổng cuối                     = 150 + 62 = 212

Tổng trong S-P1                = 110 + 70 + 0 = 180
Phần hiệu ứng còn thiếu        = 15 + 5 + 12 = 32
Đối chiếu theo ảnh phục hồi    = 180 + 32 = 212
```

Hai cách tính độc lập theo cấu trúc phải khớp. Nhưng tổng 212 vẫn chưa đủ: cộng nhầm +5 cho A và thiếu +5 ở C có thể giữ nguyên tổng. Vì vậy phải đối chiếu theo từng nhóm và từng khóa.

| Bất biến cuối | Giá trị kỳ vọng |
|---|---|
| Tập phiếu được chấp nhận | Đúng `{R01, R02, R03, R04, R05}` với nguyên nội dung |
| Trạng thái năm phiếu | Đều DONE sau khi mô phỏng hoàn tất xử lý |
| Tập biên nhận thành công | Đúng `{K01, K02, K03, K04, K05}`, mỗi khóa một lần |
| Ánh xạ sự kiện–phiếu–khóa | E01/R01/K01 đến E05/R05/K05, không tráo nội dung |
| Điểm từng nhóm | A = 125; B = 82; C = 5 |
| Tổng điểm | 212 |
| Hiệu ứng từ KX | 0 |
| Ngoại lệ MX | Có lý do lưu trong hồ sơ; không nhập vào nghiệp vụ |

Trước gián đoạn, K01/K02/K04 đã có hiệu ứng trên lịch sử cũ nên tổng lúc đó là `150 + 10 + 20 + 5 = 185`. K03/K05 còn chờ. Tổng cuối 212 không cần bằng 185: tiêu chí của ca là hoàn thành mọi phiếu đã chấp nhận, bao gồm 27 điểm còn chờ trước gián đoạn. Đây là **phục hồi dữ liệu rồi hoàn tất nghĩa vụ tồn đọng**, không phải tuyên bố ảnh 09:58:30 vốn đã có mọi hiệu ứng ở trạng thái cuối.

### 7.2. Lần đối soát thứ hai

| Nhóm khóa | Biên nhận sau lần đối chiếu thứ nhất | Hiệu ứng mới khi xét cùng đầu vào lần hai |
|---|---|---:|
| K01, K02 | Đã có và khớp | 0 |
| K03, K04, K05 | Đã có và khớp trong trạng thái cuối mô phỏng | 0 |
| KX | Không có nguồn hợp lệ | 0 |

Tập biên nhận vẫn có 5 phần tử; điểm vẫn là 125, 82, 5. MX vẫn là ngoại lệ đã phân loại, không biến thành công việc hợp lệ chỉ vì xuất hiện nhiều lần. Đây là thuộc tính idempotent mong muốn của **kết quả nghiệp vụ**. Nó không có nghĩa broker chỉ giao một lần, worker chỉ bắt đầu một lần hoặc không có log lặp.

Nếu ảnh dữ liệu bị lùi lần nữa, phải đánh giá lại cả hiệu ứng và biên nhận trong ảnh mới. Bảo đảm ở trên không cho phép giữ một biên nhận từ lịch sử khác rồi ghép tùy ý với số điểm cũ.

## 8. Đo thời gian phục hồi và cửa sổ mất dữ liệu

### 8.1. Phép tính RTO của ca

Mốc kết thúc theo hợp đồng bài là 10:25:00, không phải mốc worker sẵn sàng 10:10:00 hay mốc ảnh CSDL sẵn sàng 10:14:00.

```text
Thời gian phục hồi mô phỏng = 10:25:00 - 10:00:00 = 25 phút
Dư địa so với mục tiêu      = 30 - 25 = 5 phút
Kết luận                   = đạt RTO mục tiêu trong dòng thời gian giả định
```

Đối chiếu các khoảng nối tiếp của đường hoàn thành:

| Khoảng | Thời lượng |
|---|---:|
| Gián đoạn → nhận biết | 2 phút |
| Nhận biết → chốt hồ sơ và ranh giới | 4 phút |
| Chốt hồ sơ → có ảnh dữ liệu để đối chiếu | 8 phút |
| Có ảnh → hoàn tất mô phỏng hiệu ứng thiếu | 4 phút |
| Hoàn tất hiệu ứng → xong đối chiếu | 4 phút |
| Xong đối chiếu → chấp nhận tiêu chí | 3 phút |
| Tổng | 25 phút |

Nhánh worker từ 10:06 đến 10:10 nằm trong khoảng chuẩn bị dữ liệu 10:06 đến 10:14. Độ dài hai nhánh song song là `max(4, 8) = 8 phút`, không phải `4 + 8 = 12 phút`. Lấy 10:02 làm đầu đồng hồ sẽ báo 23 phút và bỏ mất 2 phút ảnh hưởng thực tế.

Một ca bàn giấy chỉ xác nhận phép tính và tính đầy đủ của tiêu chí. Nó không đo băng thông, dung lượng, thời gian mở khóa, năng lực xử lý backlog hay độ trễ của hạ tầng thật. Không dùng kết quả 25 phút làm chứng nhận hiệu năng phục hồi thực tế.

### 8.2. RPO và lượng dữ liệu mất không phải một số duy nhất

| Chỉ số | Cách tính hoặc đối chiếu | Kết quả trong ca |
|---|---|---|
| Khoảng lùi nguồn CSDL P1 | 10:00:00 − 09:58:30 | 90 giây, nằm trong mục tiêu 120 giây |
| Khoảng chưa được mốc liên tục J bao phủ | 10:00:00 − 09:59:55 | 5 giây |
| Phiếu thiếu trong S-P1 so với J | R04, R05 | 2 phiếu; 17 điểm ý định |
| Hiệu ứng còn thiếu trong S-P1 | K03, K04, K05 | 3 hiệu ứng; 32 điểm |
| Phiếu đã chấp nhận còn mất sau đối soát mô phỏng | So sánh toàn bộ R01–R05 với kết quả cuối | 0 phiếu |
| Hiệu ứng hợp lệ còn thiếu sau mô phỏng | So sánh tập khóa với biên nhận cuối | 0 hiệu ứng |
| Hiệu ứng bị lặp hoặc không có nguồn ở kết quả cuối | Theo từng khóa và từng nhóm | 0 |

J là nguồn bổ sung làm giảm khoảng chưa được nguồn ấy bao phủ xuống 5 giây. Không được nói rằng chuỗi WAL của P1 bỗng bao phủ đến 09:59:55. Hai nguồn có bản chất khác nhau; sổ J chỉ giúp dựng lại phiếu và hiệu ứng theo quy tắc đã nêu, không khôi phục mọi loại thay đổi bất kỳ của CSDL.

Giờ commit cuối trong J là 09:59:50. Lấy giờ ấy sẽ cho 10 giây, nhưng đó là tuổi của bản ghi cuối, không phải mốc liên tục 09:59:55 được đề xác nhận. Ngược lại, không được gọi RPO mục tiêu là 0 chỉ vì đếm được 0 phiếu mất trong bộ dữ liệu này.

Kết luận chính xác là: P1 đáp ứng mục tiêu khoảng lùi 2 phút; sau khi dùng J và đối soát, không còn mất phiếu hay thiếu hiệu ứng trong tập dữ kiện. Khoảng 5 giây cuối không có commit theo tiền đề riêng của đề. Nếu bỏ tiền đề này, không đủ căn cứ khẳng định 0 phiếu mất trong khoảng chưa được nguồn bao phủ.

## 9. Lỗi thường gặp và cách sửa

| Kết luận sai | Vì sao sai | Cách diễn đạt đúng |
|---|---|---|
| “Có bản sao mới nhất là phục hồi được” | Mới về giờ tạo không chứng minh đủ chuỗi hay toàn vẹn | Chọn hồ sơ theo mốc dữ liệu và bằng chứng phù hợp |
| “Có 6 thông điệp thì xử lý 6 việc” | Q có bản lặp, bản đã làm và bản không có nguồn | Phân loại theo khóa; chỉ còn 3 hiệu ứng hợp lệ thiếu |
| “R03 đã published nên bỏ qua” | Vận chuyển không phải commit nghiệp vụ | R03 còn thiếu biên nhận, vẫn có nghĩa vụ xử lý |
| “K04 từng xong nên không cần làm gì” | Hiệu ứng cũ không có trong ảnh P1 | Trong phạm vi thuần CSDL, cần tái lập hiệu ứng thiếu |
| “Worker không báo lỗi nên dữ liệu đúng” | Tính đúng không suy từ trạng thái tiến trình | Đối chiếu tập phiếu, biên nhận, payload và điểm từng nhóm |
| “Lưu khóa vào RAM là chống trùng” | Mất tiến trình là mất bộ nhớ | Cần ràng buộc và biên nhận bền vững gắn với giao dịch |
| “Ghi DONE trước rồi cộng điểm sau” | Có thể để lại DONE mà chưa có hiệu ứng | Hiệu ứng, biên nhận và DONE chung ranh giới nguyên tử |
| “Không mất phiếu nào nên RPO của hệ thống bằng 0” | Trộn kết quả một mẫu với mục tiêu và bảo đảm bao phủ | Báo riêng khoảng lùi, nguồn bổ sung và lượng thiếu thực tế |
| “CSDL sẵn sàng sau 14 phút nghĩa là RTO = 14 phút” | Chưa đủ tiêu chí hoàn tất nghiệp vụ | Thời gian phục hồi của ca là 25 phút theo tiêu chí đã chốt |

Đặc biệt, không chuyển thiết kế nội bộ này sang tác vụ gửi email hoặc tác động bên ngoài rồi giả định an toàn. Nếu nơi nhận đã thực hiện hiệu ứng nhưng biên nhận cục bộ bị lùi thời gian, việc làm lại có thể tạo tác động trùng. Khi không có bằng chứng độc lập và cơ chế khử trùng ở ranh giới đó, kết luận phải là **chưa đủ căn cứ để tự quyết định làm lại**, không phải “retry cho chắc”. Bài không yêu cầu liên hệ hay gửi gì để xác minh.

## 10. Bài thực hành

Mỗi bài dưới đây thay đổi riêng dữ kiện được nêu của ca gốc TABLETOP-PY-021; giữ nguyên các dữ kiện còn lại và không cộng dồn các biến thể. Chỉ trả lời trên giấy, không thao tác lên dữ liệu hay thành phần phần mềm. Các bài đi từ tính mốc thời gian đến xử lý xung đột, giới hạn nguồn và thiết kế nghiệm thu.

### Bài 1: kết thúc muộn hơn

Giữ nguyên tất cả dữ kiện, chỉ đổi giờ chấp nhận đủ tiêu chí thành 10:34:00. Mục tiêu RTO còn đạt không? Việc giữ nguyên điểm dữ liệu có làm thay đổi kết luận thời gian không?

**Đầu ra:** ba dòng phép tính cho thời gian phục hồi, mức vượt RTO và khoảng lùi P1; kết luận đạt/không đạt từng mục tiêu, kèm lý do không dùng mốc worker sẵn sàng để kết thúc đồng hồ.

### Bài 2: cùng khóa, khác nội dung

Một lần giao mới ghi K03 nhưng nội dung là `A|150|v1`, trong khi J vẫn ghi `A|15|v1`. Có được coi đây là bản lặp không? Có được sửa J theo thông điệp không?

**Đầu ra:** một dòng đối soát có khóa, nội dung nguồn, nội dung quan sát, phân loại và quyết định trên giấy; nêu rõ ảnh hưởng của dòng xung đột lên phép cộng điểm. Không thay thế nguồn đã được cấp bằng payload thông điệp.

### Bài 3: không có nguồn J đầy đủ

Giữ nguyên ảnh S-P1 và Q, nhưng không còn J và không có xác nhận tập commit trước `T0`. Có thể dùng M04/M05 làm bằng chứng duy nhất để tuyên bố đã tái lập mọi phiếu không?

**Đầu ra:** một kết luận có giới hạn về tính đầy đủ, hai loại bằng chứng còn thiếu cần có trong một hồ sơ giả định, và giải thích vì sao không thể tính số phiếu mất chính xác từ Q. Không tìm thêm nguồn thật hay tự tạo phiếu nghiệp vụ.

### Bài 4: tổng đúng, phân bố sai

Một bản kết quả có A = 130, B = 82, C = 0; có 5 hàng biên nhận. Chỉ hai con số “tổng 212” và “5 biên nhận” có đủ để chấp nhận không?

**Đầu ra:** một ma trận nghiệm thu ít nhất bốn dòng gồm điều kiện, bằng chứng được cấp và kết luận đạt/không đạt/chưa đủ bằng chứng. Phủ tổng điểm, điểm từng nhóm, tập khóa duy nhất và ánh xạ nội dung; kết thúc bằng quyết định cho hồ sơ và điều kiện kiểm tra lần hai. Không giả định năm hàng biên nhận đã chứng minh đúng năm khóa.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

1. **Bài 1:** `10:34:00 − 10:00:00 = 34 phút`; vượt `34 − 30 = 4 phút`, nên không đạt RTO 30 phút. Khoảng lùi P1 vẫn là `10:00:00 − 09:58:30 = 90 giây ≤ 120 giây`, đạt mục tiêu RPO được cấp. Điểm dữ liệu không bù được vi phạm thời gian; worker sẵn sàng chưa chứng minh đủ bất biến hay đã được chấp nhận phục hồi.
2. **Bài 2:** dòng đối soát là `K03; nguồn A|15|v1; quan sát A|150|v1; xung đột payload; không áp dụng dòng xung đột`. Không coi đây là bản lặp vô hại và không sửa J. Phần +150 đóng góp 0 điểm; nghĩa vụ hợp lệ +15 cho A theo J vẫn được xét riêng cùng biên nhận. Cùng khóa chỉ được chống trùng khi nội dung khớp; hồ sơ giữ cả hai nội dung và lý do dừng quyết định cho dòng xung đột.
3. **Bài 3:** không đủ căn cứ tuyên bố tái lập đầy đủ hoặc mất 0 phiếu. Hồ sơ giả định còn thiếu bằng chứng commit của từng phiếu với khóa và payload nguyên vẹn, cùng bằng chứng phạm vi bao phủ liên tục/tính đầy đủ đến mốc xác định. Q chỉ cho thấy các lần giao: một phiếu mất cả khỏi S-P1 lẫn Q sẽ không được phát hiện, còn một payload trong Q không tự chứng minh đã commit. Vì thế số phiếu mất chính xác là **chưa xác định**, không phải mặc định bằng hai dòng M04/M05.
4. **Bài 4:** ma trận tối thiểu như sau. Hồ sơ bị trả lại do sai phân bố điểm; các điều kiện thiếu bằng chứng không được tự đánh dấu đạt.

| Điều kiện | Bằng chứng trong bản kết quả | Kết luận |
|---|---|---|
| Tổng bằng 212 | `130 + 82 + 0 = 212` | Đạt riêng tổng; không chứng minh phân bố |
| Từng nhóm bằng A = 125, B = 82, C = 5 | A lệch +5, B khớp, C lệch −5 | Không đạt; K04 phải gắn với nhóm C |
| Đúng tập K01–K05, mỗi khóa một lần | Chỉ biết có 5 hàng | Chưa đủ bằng chứng; số hàng không chứng minh duy nhất hay đủ tập |
| Nội dung từng khóa khớp J | Không cấp nội dung 5 hàng | Chưa đủ bằng chứng; cần đối chiếu phiếu, nhóm, điểm, phiên bản |

Lần kiểm tra thứ hai chỉ đạt khi cùng đầu vào không sinh hiệu ứng mới, điểm từng nhóm không đổi và toàn bộ biên nhận vẫn khớp nguồn. Phải ghi đó là kết quả kỳ vọng của đặc tả trên giấy, không phải một phép thử đã chạy.

</details>

## 11. Sản phẩm mẫu: biên bản kết luận cho đồ án

Biên bản có thể trình bày ngắn gọn như dưới đây. Toàn bộ trạng thái vẫn là giả định của TABLETOP-PY-021:

> **Phạm vi:** chỉ phân tích dữ liệu tổng hợp trên giấy; không thao tác hệ thống.
>
> **Nguồn và phiên bản:** chọn P1 tại 09:58:30 UTC; S-P1 và J thứ tự 1–5; bộ nhãn app-r7/schema-3/event-v1/deps-d7. P2 chưa đủ chứng cứ nên không dùng.
>
> **Sai khác:** ảnh thiếu R04/R05; R03 có nhưng chưa có hiệu ứng. Các khóa cần hiệu ứng trong ảnh là K03/K04/K05. M01 là giao lại đã hoàn tất; M03a/M03b cùng một hiệu ứng; MX không có nguồn hợp lệ.
>
> **Kết quả kỳ vọng:** A = 125, B = 82, C = 5; năm phiếu đúng nội dung đều DONE; năm biên nhận duy nhất K01–K05; không có hiệu ứng KX. Xét lại cùng đầu vào không đổi kết quả.
>
> **Thời gian và dữ liệu:** thời gian phục hồi mô phỏng 25 phút, đạt mục tiêu 30 phút. Khoảng lùi P1 là 90 giây, đạt mục tiêu 120 giây. J bao phủ đến 09:59:55; 5 giây cuối không có commit theo đề. Sau đối soát không còn thiếu phiếu hoặc hiệu ứng trong tập dữ kiện.
>
> **Giới hạn bằng chứng:** đã chứng minh phép tính, các tập sai khác và đặc tả chống trùng cho mô hình. Chưa chứng minh tốc độ phục hồi, tính toàn vẹn bản sao, hành vi broker, tương thích phần mềm hoặc năng lực worker trên môi trường thực. Không có thao tác phục hồi thật nào đã diễn ra.

Ba lựa chọn thiết kế của sản phẩm mẫu:

1. **Gắn nguồn với từng kết luận:** P1 cung cấp trạng thái ảnh, J cung cấp tập phiếu; ma trận ở mục 5 nối từng khóa với quyết định. Nhờ vậy có thể phân biệt phiếu thiếu R04/R05 với nghĩa vụ tồn đọng R03, thay vì dùng Q như nguồn nghiệp vụ.
2. **Đối chiếu cả tập và giá trị:** tập K01–K05, payload và điểm từng nhóm bổ sung cho tổng 212. Cách này phát hiện bản kết quả tổng đúng nhưng cộng sai nhóm, điều số hàng biên nhận cũng không chứng minh được.
3. **Tách các loại bằng chứng:** 25 phút, 90 giây và 0 phiếu còn thiếu trả lời ba câu hỏi khác nhau. Nêu rõ chúng dựa trên bảng tổng hợp giúp người duyệt không nhầm diễn tập tính toán với phép đo hay chứng nhận khôi phục thật.

**Nhánh ngoại lệ đầu-cuối:** P2 bị loại khỏi căn cứ do chưa đủ bằng chứng; MX được lưu lý do không có nguồn, không tạo RX hay hiệu ứng KX, rồi được kiểm lại trong bất biến cuối. Ngoại lệ đã phân loại không bị giấu đi chỉ để báo “không còn lỗi”.

Một biên bản tốt giúp người đọc truy ngược mỗi kết luận đến bảng nguồn. Nó cũng nói rõ điều chưa biết. Với đồ án ứng dụng Python, giá trị của buổi diễn tập không nằm ở việc ghi “backup thành công”, mà ở khả năng giải thích ứng dụng trở lại trạng thái đúng nào, bằng nguồn nào, trong khoảng thời gian nào và với nghĩa vụ nghiệp vụ nào còn tồn đọng.

## Câu hỏi tự kiểm tra

1. Vì sao một phiếu có `published` nhưng thiếu biên nhận chưa thể được coi là DONE?
2. Trong mô hình này, vì sao một tập khóa đã thấy trong RAM không thay được biên nhận bền vững và ranh giới nguyên tử?
3. Mã lần giao M03a/M03b và khóa hiệu ứng K03 khác nhau ở điểm nào khi xác định công việc nghiệp vụ?
4. Vì sao mốc bao phủ liên tục của một nguồn có thể muộn hơn giờ commit bản ghi cuối trong nguồn đó?
5. Nếu hiệu ứng nằm ở hệ thống ngoài thay vì cùng CSDL với biên nhận, điều gì không còn được suy ra an toàn từ việc thiếu biên nhận trong ảnh cũ?
6. Một biên bản bàn giấy đúng về các tập dữ liệu và phép tính đã chứng minh được năng lực phục hồi hạ tầng thật chưa? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. `published` chỉ là bằng chứng vận chuyển. Theo đặc tả, chỉ hiệu ứng commit cùng biên nhận và trạng thái phiếu mới chứng minh hoàn thành; mất thông điệp không xóa nghĩa vụ còn thiếu.
2. RAM có thể mất khi tiến trình thay đổi, còn kiểm tra trước khi ghi không loại được hai lần giao đồng thời. Biên nhận bền vững dưới khóa duy nhất, gắn nguyên tử với hiệu ứng, mới là căn cứ trong mô hình để xem lại mà không cộng lần nữa.
3. M03a và M03b nhận diện hai lần giao; K03 nhận diện một hiệu ứng nghiệp vụ ổn định. Dùng mã lần giao làm khóa sẽ cho phép hai lần cộng dù chúng cùng phiếu R03 và cùng nội dung.
4. Mốc bao phủ nói rằng nguồn đã xác nhận toàn bộ commit đến một thời điểm, kể cả khi đoạn cuối không có commit. Giờ của hàng cuối chỉ nói hàng ấy cũ bao lâu; nó không tự xác nhận có hay không hàng bị thiếu sau đó.
5. Không thể suy ra hiệu ứng chưa từng xảy ra rồi quyết định làm lại. Hệ thống ngoài có thể đã thực hiện trong khi ảnh CSDL cục bộ bị lùi; thiếu bằng chứng độc lập và cơ chế chống trùng ở ranh giới ấy thì phải ghi chưa đủ căn cứ.
6. Chưa. Biên bản chỉ kiểm chứng suy luận trong các giả định được cấp; không đo độ trễ, năng lực worker, tính toàn vẹn bản sao hay hành vi broker. Vì thế kết quả 25 phút không phải thời gian phục hồi đã đo trên hạ tầng thật.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ chỉ dùng dữ kiện tổng hợp và nêu rõ không kết nối, chạy mã, thay đổi dữ liệu hay tạo sự cố thật.
- [ ] Tiêu chí Tready được chốt trước phép tính, gồm bất biến nghiệp vụ và chấp nhận giả định, không chỉ trạng thái web/worker.
- [ ] Bộ nhãn app-r7/schema-3/event-v1/deps-d7 và phạm vi ảnh S-P1 được ghi đúng, không được xem là kết quả tương thích đã thử nghiệm.
- [ ] Chọn P1 theo mốc bao phủ 09:58:30; P2 được đánh dấu chưa đủ bằng chứng, không kết luận tùy tiện là hỏng.
- [ ] Tách được hai phiếu thiếu R04/R05 với ba hiệu ứng thiếu K03/K04/K05; không gọi R03 là phiếu bị mất.
- [ ] Ma trận ghi đủ từng khóa K01–K05 và KX, nhận diện M03a/M03b cùng hiệu ứng và MX không có nguồn.
- [ ] Đối chiếu tập phiếu, nội dung, khóa duy nhất và điểm từng nhóm 125/82/5, không chỉ tổng 212 hoặc số hàng.
- [ ] Đặc tả lần xem lại giữ cùng khóa, cùng nội dung, hiệu ứng gắn nguyên tử với biên nhận; không dùng mã lần chạy làm khóa mới.
- [ ] Phép tính cho ra 25 phút và dư 5 phút so với RTO; nhánh song song 4/8 phút chỉ góp 8 phút vào đường hoàn thành.
- [ ] Báo riêng khoảng lùi P1 90 giây, khoảng J chưa bao phủ 5 giây, 2 phiếu thiếu trong ảnh và 0 phiếu còn thiếu sau đối soát theo tiền đề không có commit cuối cửa sổ.
- [ ] Hồ sơ nêu giới hạn của diễn tập bàn giấy và không tự mở rộng kết luận sang hiệu ứng bên ngoài hay phục hồi hệ thống thật.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và giới hạn của mô hình, không phải yêu cầu thực hiện lệnh hay triển khai hệ thống trong bài.

1. [AWS Well-Architected: Availability and recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html) — Tra định nghĩa RTO/RPO và phân biệt mục tiêu phục hồi với kết quả của một ca.
2. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) — Tra vấn đề ghi dữ liệu kèm phát sự kiện và lý do bên tiêu thụ cần chịu được thông điệp lặp.
3. [PostgreSQL 18: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/18/continuous-archiving.html) — Tra quan hệ giữa bản nền và chuỗi WAL liên tục, cùng giới hạn của dump logic đối với cách phục hồi này.
4. [PostgreSQL 18: Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) — Tra tính duy nhất của khóa, ràng buộc không rỗng và vì sao chỉ đếm số hàng chưa chứng minh đúng tập khóa.
5. [PostgreSQL 18: Transactions](https://www.postgresql.org/docs/18/tutorial-transactions.html) — Tra tính nguyên tử để lý giải yêu cầu gắn hiệu ứng, biên nhận và DONE trong cùng giao dịch của mô hình.
6. [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) và [Celery: task_reject_on_worker_lost](https://docs.celeryq.dev/en/stable/userguide/configuration.html#task-reject-on-worker-lost) — Tra idempotency, xác nhận thông điệp và giới hạn của lựa chọn `acks_late`; cấu hình giao lại không tự chứng minh tính đúng nghiệp vụ.
