# Vẽ sơ đồ tuần tự khi nhiều hệ thống cùng xử lý một giao dịch

## 1. Mục tiêu của bài học

Một người bấm Gửi chỉ thấy một hành động, nhưng phía sau có thể là hệ thống tiếp nhận phiếu, nguồn xác minh chứng từ và hệ thống tạo tác vụ duyệt. Nếu không làm rõ tương tác, nhóm dễ hiểu “đã gửi”, “đã nhận”, “đã tạo tác vụ” và “đã duyệt” như cùng một kết quả. Khi mất phản hồi, mỗi bên còn có thể biết một trạng thái khác nhau về cùng giao dịch.

Sơ đồ tuần tự giúp BA diễn đạt **ai gửi gì cho ai, theo điều kiện nào, bên nào biết hoặc ghi nhận kết quả ở từng bước**. Trong chương kiểm chứng tích hợp, sơ đồ còn là cầu nối từ yêu cầu/quy tắc sang hợp đồng, dữ liệu, ca thử và bằng chứng đối soát.

Sau bài này, người học có thể:

- Chọn phạm vi một kịch bản, xác định bên tham gia và trách nhiệm dữ liệu/quyết định.
- Vẽ lời gọi, phản hồi và sự kiện; dùng nhánh, lặp hoặc song song với điều kiện rõ.
- Giữ đúng thứ tự kiểm tra tiền, chứng từ rồi cấp duyệt trong ca phiếu.
- Biểu diễn mất phản hồi, kết quả chưa biết, gửi trùng và sự kiện đến sai thứ tự mà không tự tạo thêm tác động.
- Đặt điểm quan sát để đo chờ, sai cấp và đối soát các bên.
- Chuyển sơ đồ thành câu hỏi hợp đồng và ca kiểm chứng, đồng thời nói rõ điều sơ đồ chưa chứng minh.

Mọi tên hệ thống, mã, cách chia trách nhiệm, trạng thái và cơ chế kỹ thuật bổ sung trong bài đều là **giả lập hoặc đề xuất**. Chúng không mô tả kiến trúc đã có của một tổ chức. Các quy tắc và dữ liệu nghiệp vụ được nêu trực tiếp ở từng ca là đầu vào của bài tập; các ca độc lập không cộng dồn.

## 2. Chọn đúng câu hỏi và phạm vi

### 2.1. Sơ đồ tuần tự bổ sung điều gì?

BPMN có thể mô tả công việc/trách nhiệm và luồng xử lý; DMN có thể diễn đạt điều kiện ra quyết định; sơ đồ tuần tự tập trung vào **tương tác của một kịch bản giữa các bên**. Ví dụ: hệ thống phiếu nhận số tiền, hỏi nguồn chứng từ, chọn cấp theo quy tắc rồi yêu cầu tạo tác vụ. Một mũi tên “duyệt phiếu” không thay được việc xác định các bước đó.

Các câu hỏi phù hợp:

| Câu hỏi | Điều cần thấy trên sơ đồ hoặc ghi chú đi kèm |
|---|---|
| Ai khởi phát? | người/hệ thống, sự kiện bắt đầu và dữ kiện đã có |
| Ai kiểm tra điều kiện? | bên thực hiện, nguồn và thứ tự kiểm tra |
| Ai quyết định, ai thực thi? | chọn cấp ở đâu, tác vụ thực được tạo ở đâu |
| Bên gửi chờ điều gì? | phản hồi của lời gọi hay một kết quả nghiệp vụ đến sau |
| Trạng thái được ghi ở đâu? | hồ sơ, tác vụ, giao dịch tiền hoặc sự kiện nguồn |
| Nếu không nhận phản hồi? | phần đã biết/chưa biết, tra cứu/gửi lại theo hợp đồng |
| Làm sao kiểm chứng? | khóa liên kết, bản/ca, log và kết quả thực ở từng bên |

Sơ đồ không tự chứng minh hệ thống đã thực hiện đúng. Nó cũng không tự cung cấp đầy đủ schema, phân quyền, SLA, thuật toán đồng thời hoặc khả năng phục hồi. Phần nào cần thiết cho kết luận mà chưa có nguồn phải được ghi thành câu hỏi cần làm rõ.

### 2.2. Một giao dịch nghiệp vụ không mặc nhiên là một transaction cơ sở dữ liệu

Trong bài, “một giao dịch” có thể là một ý định tạo phiếu hoặc hoàn tiền. Nó có thể đi qua nhiều lần gọi, hàng đợi và nhiều lần ghi cục bộ ở các hệ thống khác nhau. Vẽ một khung quanh tất cả không làm các lần ghi đó tự cùng commit hoặc cùng rollback.

Ví dụ giả lập: hệ thống tác vụ đã tạo việc T1 nhưng hệ thống phiếu chưa nhận phản hồi. Hai bên tạm thời có hiểu biết khác nhau: bên tác vụ biết T1 tồn tại, bên phiếu chưa xác nhận được kết quả. Không nên vẽ “timeout → tạo phiếu mới” như kết luận đương nhiên.

Nếu đặc tả cần tính nguyên tử, không lặp tác động hoặc nhất quán sau sự cố, phải xác định ranh giới, cơ chế và bằng chứng tương ứng. BA cần diễn đạt kết quả bắt buộc và ngoại lệ; kỹ sư cùng các chủ hệ thống xác nhận cách thực hiện. Không gán một khả năng chưa có chỉ vì sơ đồ trông liền mạch.

### 2.3. Viết thẻ kịch bản trước khi vẽ

Mẫu **đề xuất**:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Mã/phiên bản | định danh sơ đồ và quan hệ với yêu cầu/hợp đồng |
| Mục tiêu | kết quả nghiệp vụ cần đạt, không chỉ mã phản hồi |
| Điểm bắt đầu | ai gửi, dữ liệu/trạng thái nào đã có |
| Điểm kết thúc | đã xác nhận điều gì; phần nào chưa thuộc kịch bản |
| Bên tham gia | trách nhiệm và phần nội bộ được lược bỏ |
| Tiền điều kiện | quyền, dữ liệu, phiên bản và giả định đã được xác nhận |
| Nhánh quan trọng | sai dữ liệu, thiếu/chưa rõ nguồn, mất phản hồi, gửi lại |
| Tác động | ghi hồ sơ, tạo tác vụ, chuyển tiền, cập nhật trạng thái |
| Câu hỏi mở | nguồn/điều kiện/cơ chế chưa được xác nhận |

Ví dụ thẻ giả lập `SEQ-P@1`: từ gửi phiếu tới tạo tác vụ chờ tại cấp phù hợp, kèm mốc bắt đầu xử lý để minh họa đo chờ. Quyết định chấp thuận/từ chối của người duyệt nằm ngoài phần chính. Không ghi kết thúc là “phiếu đã được duyệt” khi mới tạo tác vụ.

## 3. Quy ước đọc và viết sơ đồ

### 3.1. Thành phần tối thiểu

| Thành phần | Cách đọc trong bài |
|---|---|
| Actor | người hoặc vai trò bên ngoài tương tác đang mô tả |
| Participant/lifeline | bên tham gia; có thể là hệ thống hoặc thành phần ở mức chi tiết đã chọn |
| Message | một lần gửi từ bên này tới bên kia, có tên và dữ kiện cần thiết |
| Self-message | xử lý nội bộ đáng thể hiện ở mức sơ đồ này |
| Activation, nếu dùng | khoảng thực hiện được biểu diễn; không tự là số đo độ trễ |
| Note | giả định, ranh giới, trạng thái hoặc câu hỏi cần làm rõ |

Đọc theo chiều từ trên xuống trên từng lifeline và theo các quan hệ gửi–nhận/phụ thuộc được vẽ. Khoảng cách dọc không mặc nhiên là số giây. Hai mũi tên nằm ở hai nhánh độc lập không tự tạo một thứ tự toàn cục giữa mọi hệ thống. Muốn nói một bước phải xảy ra trước bước khác, cần thể hiện quan hệ đó; không dựa vào việc đặt chữ cao/thấp trên trang.

Bài dùng Mermaid để giữ mã sơ đồ có thể sửa trong Markdown. Theo quy ước của bài: `A->>B` biểu diễn lời gọi mà luồng đang cần kết quả; `B-->>A` biểu diễn phản hồi; `A-)B` biểu diễn gửi bất đồng bộ. Đây là cách dùng trong các ví dụ; ý nghĩa nghiệp vụ vẫn phải nằm ở tên thông điệp và hợp đồng. Cú pháp mũi tên được mô tả trong [tài liệu sơ đồ tuần tự của Mermaid](https://mermaid.js.org/syntax/sequenceDiagram.html).

Một sự kiện bất đồng bộ vẫn có thể có xác nhận nhận hoặc thông điệp kết quả riêng. Xác nhận đã nhận/lưu bền khác với đã hoàn tất nghiệp vụ. Nếu kênh là HTTP nhưng xử lý diễn ra sau, tách phản hồi tiếp nhận khỏi kết quả sau; không đồng nhất giao thức truyền với thời điểm hoàn tất.

### 3.2. Nhánh, tùy chọn, lặp và song song

| Khối | Dùng khi | Điều phải nói rõ trong kịch bản |
|---|---|---|
| `alt` / `else` | chọn nhánh theo điều kiện | điều kiện nào đúng, nguồn của điều kiện và phần còn lại |
| `opt` | một phần có thể thực hiện hoặc bỏ qua | điều kiện thực hiện |
| `loop` | lặp một tương tác | điều kiện vào/tiếp tục/dừng; tránh lặp vô hạn không chủ đích |
| `par` / `and` | các nhánh có thể thực hiện độc lập/song song | phụ thuộc, điểm chờ kết quả và xử lý kết quả từng nhánh |

Các toán tử tương tác/guard giúp gom những đường diễn tiến có điều kiện; nhánh song song có thể xen kẽ nhưng vẫn phải giữ các ràng buộc thứ tự trong từng nhánh. Tham khảo cách giải thích [combined fragments](https://www.uml-diagrams.org/sequence-diagrams-combined-fragment.html). Trong các quy tắc quyết định của bài, viết điều kiện loại trừ nhau để người đọc không phải đoán ưu tiên.

Ví dụ không phù hợp: `par kiểm tra tiền` và `and chọn cấp` khi cấp chỉ được chọn sau tiền hợp lệ, đủ chứng từ. Tối ưu kỹ thuật nếu có phải giữ hành vi nghiệp vụ bắt buộc và được xác nhận; không dùng `par` để che mất điều kiện trước.

Không cần dùng mọi ký hiệu trong một sơ đồ. Với tình huống dễ đọc bằng vài lời gọi và một `alt`, thêm activation, vòng lặp, database và broker có thể làm người học khó nhìn thấy quy tắc quan trọng.

## 4. Từ lời kể sang danh sách thông điệp

### 4.1. Xác định trách nhiệm trước khi đặt lifeline

Với ca phiếu, phân chia dưới đây là **đề xuất để học**, chưa phải lựa chọn kiến trúc:

| Bên | Trách nhiệm giả lập | Không được tự suy |
|---|---|---|
| Người gửi | cung cấp dữ kiện, bổ sung khi được trả | có thể tự xác nhận mọi chứng từ là đủ |
| Giao diện | nhận nhập, hiển thị trạng thái/kết quả | khóa nút là đủ chống tạo tác vụ trùng |
| Hệ thống phiếu | kiểm tra tiền, điều phối xác minh, chọn cấp theo nguồn quy tắc, liên kết kết quả | một lần gọi thành công nghĩa là đã được duyệt |
| Nguồn xác minh chứng từ | trả kết quả có nghĩa/phạm vi/phiên bản đã xác nhận | có tệp là đã đầy đủ |
| Hệ thống tác vụ duyệt | tạo/tra cứu tác vụ, ghi cấp thực và các mốc thuộc nó | bên gọi biết kết quả dù phản hồi bị mất |
| Người duyệt | bắt đầu/xử lý tác vụ theo quyền | là người quyết định mọi thay đổi thiết kế hệ thống |

Có thể một sản phẩm đảm nhiệm nhiều trách nhiệm, hoặc một trách nhiệm do nhiều thành phần phối hợp. Chỉ tách thêm lifeline khi ranh giới đó giúp giải quyết câu hỏi tích hợp. Nếu bên ngoài không biết chi tiết nội bộ nhà cung cấp, dùng hộp đen và hợp đồng quan sát được; không tự vẽ cơ sở dữ liệu của họ như sự thật.

### 4.2. Đặt tên thông điệp theo ý định và kết quả

“Gửi dữ liệu”, “xử lý” hay “OK” thường không đủ. Ưu tiên tên như:

```text
Tiếp nhận ý định gửi phiếu(intentId, tiền, bộ_chứng_từ, phiên_bản)
Tra kết quả xác minh(bộ_chứng_từ, phiên_bản)
Kết quả xác minh(FULL/MISSING/UNKNOWN, nguồn, phiên_bản)
Tạo hoặc trả tác vụ cho cùng ý định(intentId, cấp, dữ_kiện_đã_chốt)
Tác vụ đã ghi(taskId, cấp_thực, vào_hàng_đợi_lúc)
Tra kết quả theo ý định(intentId)
Bắt đầu xử lý(taskId)
```

Tên trường/trạng thái này là đề xuất minh họa, không phải schema bắt buộc. Ghi dữ kiện quyết định, định danh, phiên bản và kết quả cần đối chiếu; đặt chi tiết trường/mã lỗi trong hợp đồng đi kèm thay vì nhét toàn bộ JSON lên mũi tên.

Với mỗi thông điệp, hỏi: bên gửi biết gì; bên nhận cần gì để quyết định; điều gì được ghi bền; phản hồi xác nhận phạm vi nào; nếu lời gọi bị gián đoạn thì bên nào có thể tra cứu kết quả. Một self-message “kiểm tra trùng” chưa trả lời đầy đủ các câu hỏi đó.

### 4.3. Tách định danh theo mục đích

| Loại khóa đề xuất | Dùng để liên kết | Lưu ý |
|---|---|---|
| Mã hồ sơ | dữ kiện/lịch sử của phiếu | một hồ sơ có thể có nhiều lần bổ sung |
| Mã ý định thao tác | các lần gửi lại của cùng một ý định trong phạm vi hợp đồng | cần biết nơi sinh, nội dung gắn vào, hiệu lực và cách xử lý xung đột |
| Mã lần gọi/trace | một lần truyền/xử lý để điều tra | nhiều lần gọi có thể cùng ý định; trace không tự chống tác động lặp |
| Mã tác vụ/giao dịch | tác động thực bên nhận | cần nối được với hồ sơ/ý định |
| Cặp mã vận đơn–mã sự kiện | một sự kiện trong ca giao hàng | không gộp hai vận đơn chỉ vì cùng mã sự kiện |

Không dùng số tiền làm khóa ý định: hai giao dịch hợp lệ có thể cùng số tiền. Không phát một mã ý định mới cho mọi retry nếu hợp đồng yêu cầu nhận ra cùng thao tác. Khi người gửi thay đổi dữ kiện, phải làm rõ đó là bản sửa/lần nộp mới hay replay cùng nội dung; không đoán từ việc bấm cùng nút.

## 5. Ví dụ trung tâm: tiếp nhận phiếu và chọn cấp

### 5.1. Giữ nguồn quy tắc ngay cạnh sơ đồ

Quy tắc của bài:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước khi chọn cấp**.
3. Tiền hợp lệ, đủ chứng từ: dưới 20000000 đồng trưởng bộ phận duyệt; từ 20000000 đồng giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp; chi tiết mốc/tập đo phải làm rõ.

FULL trong ví dụ nghĩa là **đã được xác minh đủ chứng từ**, không chỉ có tệp. MISSING là thiếu đã xác nhận. UNKNOWN hoặc nguồn lỗi/chưa có kết quả không tự là FULL/MISSING. Hướng giữ chờ xác minh cho UNKNOWN là **đề xuất cần xác nhận**, không phải quy tắc đã được nguồn bài cho sẵn.

| Tiền | Chứng từ | Kết quả theo nguồn/đề xuất được phân biệt |
|---|---|---|
| không phải số nguyên dương | bất kỳ | xử lý tiền không hợp lệ trước; chưa chọn cấp |
| hợp lệ | MISSING | trả bổ sung; chưa chọn cấp |
| hợp lệ, dưới 20000000 | FULL | trưởng bộ phận |
| hợp lệ, từ 20000000 | FULL | giám đốc |
| hợp lệ | UNKNOWN/không xác minh được | chưa đủ căn cứ chọn cấp; áp cơ chế xác minh được xác nhận |

Không làm tròn để đổi cấp. Đúng 20000000/FULL thuộc giám đốc. Chi tiết biểu diễn số ở giao diện/API phải giữ được nghĩa số nguyên đồng; quy tắc phía giao diện không thay kiểm tra ở bên chịu trách nhiệm tiếp nhận.

### 5.2. Sơ đồ đề xuất cho các đường trả lời đã biết

Sơ đồ sau giả định hợp đồng tạo/tra tác vụ theo cùng ý định đã được thống nhất và nguồn chứng từ có kết quả đủ nghĩa. Nó thể hiện đường có phản hồi xác định; tình huống mất phản hồi được tách ở phần 6. Việc lưu và chống tác động lặp chưa được chứng minh chỉ bằng tên lời gọi.

```mermaid
sequenceDiagram
    actor U as Người gửi
    participant UI as Giao diện
    participant P as Hệ thống phiếu
    participant D as Nguồn xác minh chứng từ
    participant W as Hệ thống tác vụ duyệt
    actor A as Người duyệt
    U->>UI: Gửi tiền và bộ chứng từ
    UI->>P: Tiếp nhận ý định gửi phiếu
    P->>P: Kiểm tra tiền là số nguyên dương
    alt Tiền không hợp lệ
        P-->>UI: Lỗi dữ liệu tiền, chưa chọn cấp
        UI-->>U: Yêu cầu sửa tiền
    else Tiền hợp lệ
        P->>D: Tra xác minh bộ chứng từ và phiên bản
        D-->>P: Kết quả cùng nguồn và phiên bản
        alt MISSING đã xác nhận
            P->>P: Ghi trạng thái trả bổ sung
            P-->>UI: Trả bổ sung, chưa chọn cấp
            UI-->>U: Nội dung cần bổ sung
        else FULL đã xác minh
            alt Tiền dưới 20000000
                P->>P: Chọn trưởng bộ phận
            else Tiền từ 20000000
                P->>P: Chọn giám đốc
            end
            P->>W: Tạo hoặc tra tác vụ theo cùng ý định
            W->>W: Ghi tác vụ, cấp thực và mốc vào hàng đợi
            W-->>P: Tác vụ đã ghi, mã và cấp thực
            P->>P: Liên kết tác vụ và lịch sử định tuyến
            P-->>UI: Đã chuyển xử lý, đang chờ tại cấp
            UI-->>U: Hiển thị trạng thái chờ
            Note over W,A: Một thời điểm sau, chưa phải đã duyệt
            A->>W: Bắt đầu xử lý tác vụ
            W->>W: Ghi mốc bắt đầu xử lý
            W-->>A: Dữ kiện và trạng thái tác vụ
        else UNKNOWN hoặc không xác minh được
            P->>P: Giữ chờ xác minh theo phương án đề xuất
            P-->>UI: Chưa xác định đủ, chưa chọn cấp
            UI-->>U: Trạng thái và bước tiếp theo đã thống nhất
        end
    end
```

Đây là sơ đồ thiết kế, chưa là bằng chứng chạy thật. Chữ “Tạo hoặc tra” đặt ra hợp đồng cần hiện thực và kiểm chứng; nó không làm thao tác tự có tính không lặp. Nếu thực tế dùng thông điệp bất đồng bộ, phải điều chỉnh tương tác/phản hồi/trạng thái chờ tương ứng, không giữ giả định lời gọi trả kết quả tạo ngay.

Nhánh tiền sai kết thúc phần xử lý này trước việc hỏi chứng từ/chọn cấp. Nhánh MISSING không đi xuống lời gọi tạo tác vụ. Với FULL, nhánh cấp chỉ chạy sau hai điều kiện trước. “Bắt đầu xử lý” là hành động riêng sau vào hàng đợi, không đồng nghĩa người duyệt đã chấp thuận.

### 5.3. Những gì cần đặt cạnh sơ đồ để dùng cho kiểm chứng

| Điểm | Câu hỏi/hợp đồng cần rõ | Bằng chứng có ích |
|---|---|---|
| Xác minh chứng từ | ai xác nhận đủ, theo danh mục/bản nào; kết quả còn phù hợp bộ tệp hiện tại không? | kết quả nguồn, khóa/bản liên kết, ca phân biệt upload với FULL |
| Chọn cấp | bản quy tắc và dữ kiện nào được dùng? | input đã chốt, cấp kỳ vọng theo nguồn, quyết định có phiên bản |
| Tạo tác vụ | bên nào tạo, một ý định gắn tác vụ nào; cùng khóa khác nội dung ra sao? | tác vụ thực, khóa ý định, trạng thái/kết quả, bằng chứng gửi lại |
| Chuyển trạng thái UI | phản hồi xác nhận đã nhận hay đã ghi tác vụ? | hợp đồng phản hồi, actual của tác vụ và nội dung hiển thị |
| Đo chờ | mốc vào hàng đợi/bắt đầu do bên nào ghi, cùng task/lần nào? | log/trạng thái ở nguồn chịu trách nhiệm, không chỉ thời gian trình duyệt |
| Đo sai cấp | cấp lần đầu thực được tạo/chuyển cho ai? | lịch sử định tuyến và cấp thực, không chỉ cấp mong muốn bên gửi |

Nếu nguồn chỉ có hasAttachment, còn thiếu bằng chứng để thực hiện nhánh FULL như hình. Các phương án như bổ sung nguồn hoặc có người xác minh có kiểm soát cần được xác nhận về trách nhiệm/cách làm. Không sửa quy tắc thành “có tệp là đủ” để sơ đồ khớp khả năng hiện có.

Khi bổ sung làm thay đổi dữ kiện, đánh giá lại tiền → chứng từ → cấp, giữ lịch sử và quan hệ lần nộp. Đổi cấp do dữ kiện mới hợp lệ khác với sửa cấp sai trên cùng dữ kiện. Không xóa cấp lần đầu để báo cáo trông đúng.

## 6. Vẽ kết quả chưa biết và gửi lại

### 6.1. Tách mất phản hồi khỏi thất bại nghiệp vụ

Một lần timeout có nhiều khả năng: yêu cầu chưa tới; đã tới nhưng chưa thực hiện; tác vụ đã được ghi nhưng phản hồi không tới bên gửi; hoặc kết quả đang xử lý. Bên gửi chỉ biết “chưa nhận được kết quả đúng hạn” theo dữ kiện đó, chưa biết chắc “không tạo tác vụ”.

Tài liệu [AWS Builders’ Library về retry và idempotency](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) minh họa rủi ro tạo thêm tài nguyên khi kết quả lần đầu chưa rõ, cùng cách diễn đạt ý định bằng định danh. Bài này dùng nguyên tắc đó để đặt câu hỏi cho hợp đồng phiếu; không giả định hệ thống của bài có sẵn cơ chế AWS.

Sơ đồ giả lập dưới đây chọn **một khả năng cụ thể**: bên W đã ghi T1 và phản hồi bị mất. Trong trường hợp này, cơ chế tra cứu được giả định tồn tại và trả kết quả đã ghi.

```mermaid
sequenceDiagram
    participant UI as Giao diện
    participant P as Hệ thống phiếu
    participant W as Hệ thống tác vụ duyệt
    UI->>P: Gửi ý định I1 với dữ kiện đã chốt
    P->>W: Tạo tác vụ cho I1
    W->>W: Ghi một tác vụ T1 gắn I1
    Note over P,W: Phản hồi không tới P trong lần thử này
    P->>P: Ghi kết quả chưa xác định, giữ I1
    P-->>UI: Chưa xác nhận kết quả, đang tra cứu
    UI->>P: Xem lại kết quả của I1
    P->>W: Tra kết quả I1 theo hợp đồng
    W-->>P: T1 tồn tại, cấp và trạng thái thực
    P->>P: Liên kết T1, cập nhật hiểu biết về I1
    P-->>UI: Đã có T1, hiển thị trạng thái thực
```

Không có lời gọi tạo tác vụ thứ hai trong đường diễn tiến này. Điều đó không tự chứng minh mọi sự cố đều xử lý được bằng tra cứu một lần. Nếu nguồn chưa trả lời chắc, đặc tả phải giữ trạng thái chưa biết và trách nhiệm tiếp theo, không tự chuyển sang tạo ý định mới.

### 6.2. Điền các khoảng trống trước khi vẽ vòng retry

| Câu hỏi | Nội dung cần xác nhận |
|---|---|
| Ai sinh/giữ mã ý định? | phạm vi duy nhất, liên kết hồ sơ/nội dung và các lần gọi |
| Cùng ý định, cùng nội dung? | trả kết quả đã ghi/đang xử lý thế nào, tác động nào không được tạo thêm |
| Cùng mã, khác nội dung? | cách phát hiện/xử lý xung đột, không âm thầm coi cùng hoặc mới |
| Hai bản gửi tới đồng thời? | bên chịu trách nhiệm ngăn cùng tạo hai tác vụ, bằng chứng thực thi |
| Ghi tác vụ rồi lỗi trước ghi kết quả chống lặp? | cách nối/khôi phục/đối soát, tránh khoảng trống tạo lại |
| Khi nào được gửi lại? | lỗi nào có thể thử lại, giới hạn/dừng/chuyển xử lý theo hợp đồng |
| Mã cũ tới muộn? | thời gian hiệu lực/lưu lịch sử và cách xử lý ngoài khoảng đó |
| Tra cứu chưa thấy? | có phải kết luận chắc chưa tạo không, hay dữ liệu chưa phản ánh/đang xử lý? |
| Ai tiếp nhận khi vẫn chưa rõ? | trạng thái, thông tin người dùng và nơi đối soát |

Một ghi chú “retry 3 lần” không trả lời những câu hỏi trên. Nếu muốn thêm số lần/khoảng chờ, ghi là đề xuất và xác nhận theo khả năng/điều kiện của các bên; không tự dùng số đó như SLA của đề bài.

Bằng chứng chống lặp phải nhìn được tác động thực. Có thể có nhiều lần nhận/log cho một ý định nhưng chỉ một tác vụ nghiệp vụ. Ngược lại, một dòng tổng hợp hoặc phản hồi giống nhau không đủ nếu bên nhận thực tế đã tạo hai tác vụ. Nhận trùng, ghi log trùng và tác động lặp là ba điều cần phân biệt.

### 6.3. Giới hạn của vẽ “kiểm tra rồi tạo”

Sơ đồ có hai self-message “chưa thấy mã” rồi “tạo tác vụ” chưa chứng minh an toàn khi hai yêu cầu đồng thời đều kiểm tra trước khi bên kia ghi. Cần đặc tả yêu cầu một ý định không tạo tác động ngoài hợp đồng và để thiết kế kỹ thuật xác định cơ chế nhất quán phù hợp.

Tương tự, hệ thống phiếu lưu I1 nhưng hệ thống tác vụ không nhận/không dùng I1 vẫn có thể tạo trùng ở ranh giới sau. Vẽ và kiểm chứng tới nơi phát sinh tác động. Không lấy việc giao diện khóa nút làm sự bảo đảm cho mọi kênh, retry tự động hoặc bản gửi tới muộn.

Nếu sản phẩm hiện có chưa cung cấp tra cứu/định danh đủ nghĩa, đánh dấu khoảng trống thiết kế và chọn hướng phù hợp trong quyền. Không vẽ một API chưa có như năng lực đã xác nhận để đóng vấn đề.

## 7. Ca độc lập: hai lần hoàn tiền, một yêu cầu gửi trùng

### 7.1. Xác định ý định và số dư trước khi vẽ

Dữ kiện giả lập: đơn hàng 900000 đồng, hai lần hoàn có ý định riêng là 300000 và 200000 đồng; yêu cầu thứ hai gửi trùng. Đặt mã minh họa I-R1/I-R2. Các số tiền hoàn này là số nguyên dương. Kết quả đúng:

| Diễn tiến | Ý định | Tác động mới được tính | Tổng hoàn | Còn lại |
|---|---|---|---|---|
| hoàn lần thứ nhất | I-R1 | 300000 | 300000 | 600000 |
| hoàn lần thứ hai | I-R2 | 200000 | 500000 | 400000 |
| nhận lại yêu cầu thứ hai | vẫn I-R2, cùng nội dung | 0 | 500000 | 400000 |

Ba lần nhận không phải ba ý định. Nếu ghi thêm 200000 do bản gửi trùng, tổng 700000/còn 200000 là tác động ngoài ý định của bộ dữ kiện, không phải kết quả đúng để cập nhật expected.

### 7.2. Sơ đồ cho trường hợp kết quả I-R2 đã được ghi nhận

Trong phương án giả lập này, nguồn giao dịch tiền có hợp đồng định danh đủ để nối kết quả với ý định; I-R1 đã hoàn tất, I-R2 được thực hiện và kết quả được hệ thống hoàn tiền ghi trước khi bản gửi trùng tới. Sơ đồ không bao quát mọi cửa sổ lỗi.

```mermaid
sequenceDiagram
    participant C as Ứng dụng gọi
    participant R as Hệ thống hoàn tiền
    participant F as Nguồn giao dịch tiền
    Note over C,F: I-R1 đã hoàn 300000 trên đơn 900000
    C->>R: Yêu cầu I-R2 hoàn 200000
    R->>R: Kiểm tra tiền và điều kiện hoàn theo hợp đồng
    R->>F: Thực hiện I-R2, 200000
    F->>F: Ghi giao dịch T-R2 gắn I-R2
    F-->>R: T-R2 đã hoàn 200000
    R->>R: Ghi liên kết và kết quả I-R2
    R-->>C: I-R2 thành công, tổng 500000, còn 400000
    C->>R: Gửi lại I-R2 với cùng nội dung
    R->>R: Đối chiếu ý định, nội dung và kết quả đã ghi
    R-->>C: Kết quả I-R2 đã có, không hoàn thêm
```

Không có lời gọi hoàn tiền mới ở lần gửi lại đã nhận ra kết quả. Nhưng nếu nguồn F đã ghi T-R2 rồi R lỗi trước khi lưu liên kết, phần cuối sơ đồ không còn đủ để kết luận an toàn. Cần một đường kết quả chưa biết/tra cứu theo nguồn, hoặc cơ chế gửi lại không thêm tác động đã được xác nhận tới F. Tên mũi tên “Thực hiện I-R2” chưa chứng minh F có cơ chế đó.

Điều kiện hoàn, giới hạn, đồng thời và quyền thực hiện ngoài dữ kiện bài phải có hợp đồng/nguồn phù hợp. Kiểm tra số dư ở giao diện rồi gọi tiền không tự chống hai thao tác đồng thời. Không suy rằng hệ thống hoàn tiền và nguồn tiền cùng một transaction chỉ vì chúng nằm cạnh nhau trên hình.

### 7.3. Điểm đối soát phải nối được tới tác động tiền

Cần biết mã đơn, ý định, nội dung tiền/đơn vị, các lần gọi, mã giao dịch nguồn, trạng thái và kết quả/số dư có thể đối chiếu. Màn hình còn 400000 không chứng minh một mình rằng nguồn tiền chỉ ghi đúng hai lần hoàn. Nếu có trạng thái đang chờ, thất bại hoặc chưa biết, giữ đúng nghĩa đó; không cộng như khoản đã hoàn thành.

Cùng số tiền không tự là yêu cầu trùng. Cùng mã khác nội dung cũng không tự là replay hợp lệ: cần nhánh xung đột theo hợp đồng đã chốt. Nếu tác động tiền đã phát sinh sai trong thực tế, đối soát và hành động khắc phục phải theo quyền/trạng thái thật; rollback phần mềm không tự thu hồi tiền. Bài chỉ mô phỏng, không thực hiện hoàn tiền thật.

## 8. Ca độc lập: API giao hàng sai thứ tự, trùng hoặc thất lạc

### 8.1. Tách thứ tự nguồn, thứ tự nhận và trạng thái áp dụng

Giả lập nguồn đã xác nhận thứ tự nghiệp vụ E1 → E2 → E3 cho vận đơn WB001. Đích nhận theo thứ tự E1, E3, E3, E2. Việc nguồn xác nhận thứ tự là dữ kiện riêng; không suy từ chữ E1/E2/E3 hoặc từ đồng hồ mạng.

| Lần nhận | Cặp khóa | Nhận định về nhận/định danh |
|---|---|---|
| 1 | (WB001, E1) | sự kiện duy nhất thứ nhất |
| 2 | (WB001, E3) | sự kiện duy nhất thứ hai; E2 chưa có tại đích lúc này |
| 3 | (WB001, E3) | cùng sự kiện với lần 2 nếu cùng nội dung theo hợp đồng |
| 4 | (WB001, E2) | sự kiện duy nhất thứ ba, tới sau E3 dù thứ tự nguồn ở trước |

Có bốn lần nhận và ba cặp khóa duy nhất. E3 được gửi trùng, E2 tới sai thứ tự. Cuối chuỗi E2 đã tới. Ngay sau E3 đầu tiên, chưa thấy E2 không đủ để gọi E2 thất lạc nếu chưa có tập kỳ vọng và thời hạn/đối soát phù hợp.

Chưa có ngữ nghĩa trạng thái của E1/E2/E3 trong đề. Vì vậy không tự gán chúng thành “đã lấy”, “đang giao”, “đã giao” hay tự quyết mọi sự kiện được áp dụng ngay. Cần hợp đồng để xác định chờ sự kiện trước, cập nhật tiến triển, ghi lịch sử, tác động phụ và cách đối soát.

### 8.2. Sơ đồ đề xuất cho xử lý một lần nhận

Hình sau thể hiện trách nhiệm tiếp nhận/định danh và gọi xử lý nghiệp vụ, không quyết định thuật toán trạng thái thay cho hợp đồng. Nơi lưu nhận diện được vẽ thành một bên để làm rõ bằng chứng; thực tế có thể nằm trong cùng hệ thống. Việc ghi nhận, chiếm quyền xử lý và tác động cần cơ chế nhất quán thích hợp, chưa được chứng minh bằng một lời gọi.

```mermaid
sequenceDiagram
    participant S as Nguồn giao hàng
    participant R as Bên nhận API
    participant L as Lưu vết nhận và trạng thái sự kiện
    participant B as Xử lý nghiệp vụ giao hàng
    loop Mỗi lần nhận trong chuỗi giả lập
        S-)R: Sự kiện với mã vận đơn, mã sự kiện, nội dung
        R->>L: Ghi lần nhận, đối chiếu cặp khóa và nội dung
        L-->>R: Kết quả định danh và trạng thái xử lý đã biết
        alt Cùng khóa, cùng nội dung, đã hoàn tất tác động
            R->>R: Liên kết lần nhận mới, không áp dụng lại tác động
        else Cùng khóa, cùng nội dung, còn xử lý hoặc chưa rõ kết quả
            R->>B: Tra hoặc tiếp tục theo hợp đồng, giữ cùng sự kiện
            B-->>R: Kết quả đã biết hoặc vẫn chưa xác định
        else Cùng khóa nhưng nội dung xung đột
            R->>R: Ghi xung đột và chuyển xử lý theo cơ chế đã chốt
        else Sự kiện mới hợp lệ
            R->>B: Xử lý theo thứ tự và mô hình trạng thái đã xác nhận
            B-->>R: Đã áp dụng hoặc đang chờ điều kiện
        end
    end
```

Nhánh “đã thấy khóa” không được mặc định đồng nghĩa “đã hoàn tất tác động”. Nếu ghi nhận E3 rồi lỗi trước khi xử lý, bỏ mọi bản E3 sau có thể làm sự kiện không bao giờ được áp dụng. Cần phân biệt trạng thái tiếp nhận, đang xử lý, kết quả và phần chưa biết, cùng cơ chế khôi phục/ngăn lặp tại nơi phát sinh tác động.

Tương tự, hai bản mới đến đồng thời không tự được ngăn tạo hai tác động bởi một mũi tên “đối chiếu khóa”. Thiết kế và ca kiểm chứng phải xét ranh giới đồng thời/ghi nhận–tác động. Nếu xử lý gọi tiếp sang hệ thống khác, nối cùng sự kiện/ý định tới ranh giới đó.

Sơ đồ lược bỏ xác nhận kênh truyền. Khi hợp đồng có ACK, cần nói nó xác nhận đã nhận, đã lưu bền hay đã hoàn tất nghiệp vụ; xác nhận tại thời điểm nào, khi lỗi thì phía nguồn làm gì. Không dùng một ACK mơ hồ để chứng minh cả ba mức.

### 8.3. Vẽ nhánh sai thứ tự và đối soát theo câu hỏi cần trả lời

Nếu cần làm rõ E2 tới sau E3, có thể tách sơ đồ con cho chuỗi đó: nguồn gửi E3; đích nhận/ghi khoảng trống; cơ chế trạng thái chọn chờ hoặc áp dụng theo hợp đồng; E2 tới sau được ghi và xử lý theo ngữ nghĩa. Không vẽ E2 làm lùi trạng thái chỉ vì là bản nhận cuối.

Nếu cần làm rõ thất lạc, chọn kịch bản **khác** có tập sự kiện kỳ vọng ở nguồn và bản đích còn thiếu sau mốc đã thỏa thuận. Vẽ ai yêu cầu đối soát, nguồn trả tập nào, khóa nào thiếu, trạng thái điều tra, quyền replay và cách tránh tác động lần hai. Không gọi E2 đã có ở cuối chuỗi hiện tại là sự kiện mất.

Mốc chờ/đối soát, cách xác nhận mất, thời gian lưu khóa và trách nhiệm nguồn–đích chưa được cho sẵn. Phải nêu là câu hỏi hoặc đề xuất, không đặt một số giây/phút tùy ý như SLA đã cam kết. Mã sự kiện rỗng trong một bản đã nhận là lỗi dữ liệu khác với một sự kiện chưa hề tới; cần ca riêng.

## 9. Song song, lỗi từng phần và ranh giới tác động

### 9.1. Chỉ dùng par khi các nhánh thật sự được phép độc lập

Giả lập sau khi tác vụ đã được ghi, hệ thống muốn gửi thông báo và cập nhật bản sao báo cáo. Hai việc có thể được đề xuất làm độc lập nếu hợp đồng cho phép. Khi đó cần biết:

- Việc nào bắt buộc trước khi báo kết quả cho người gửi?
- Nếu thông báo lỗi nhưng tác vụ tồn tại, trạng thái nghiệp vụ là gì?
- Bên nào thử lại thông báo, dùng định danh nào để không gửi tác động ngoài hợp đồng?
- Nếu dữ liệu báo cáo chưa cập nhật, nguồn nào trả trạng thái tác vụ đáng tin?
- Khoảng lỗi giữa ghi tác vụ và yêu cầu chuyển thông báo/báo cáo được phát hiện/khôi phục ra sao?

Đây là phần mở rộng đề xuất, không phải yêu cầu bổ sung bắt buộc của nguồn bài. Không coi lỗi thông báo là chưa có tác vụ rồi tạo tác vụ mới. Cũng không coi gửi thông báo thành công là bằng chứng tác vụ đúng cấp.

Nếu hai nhánh cần cùng kết quả nguồn hoặc thứ tự bắt buộc, thể hiện phụ thuộc thay vì đặt chúng vào `par` để sơ đồ ngắn. Đường kẻ song song không tự cam kết thời gian hoàn tất hay tính nguyên tử.

### 9.2. Khi lỗi xảy ra ở giữa

Với mỗi tác động quan trọng, đặt một câu hỏi “nếu dừng ngay sau bước này thì sao?”. Ví dụ:

| Điểm dừng giả lập | Điều phải phân biệt |
|---|---|
| sau nhận phiếu, trước xác minh | có hồ sơ/ý định nhưng chưa đủ điều kiện định tuyến |
| sau chọn cấp, trước tạo tác vụ | quyết định dự kiến khác với tác vụ thực đã ghi |
| sau ghi tác vụ, trước phản hồi | kết quả tồn tại ở bên nhận, bên gửi có thể chưa biết |
| sau hoàn tiền ở nguồn, trước ghi liên kết | không được coi chưa hoàn chỉ vì bảng cục bộ thiếu kết quả |
| sau lưu sự kiện, trước áp dụng | đã nhận khác đã hoàn tất; cần tiếp tục/đối soát không mất sự kiện |
| sau tác động, trước đánh dấu hoàn tất | cần xác minh tác động để tránh tạo lại |

Không phải mỗi điểm đều cần một sơ đồ dài riêng. Có thể dùng bảng gắn mã bước và chỉ tách sơ đồ cho bất định quan trọng. Tuy nhiên không bỏ toàn bộ lỗi từng phần rồi gọi sơ đồ happy path là đầy đủ cho tích hợp.

Một thao tác bù/khắc phục là hành động nghiệp vụ mới có điều kiện, trách nhiệm, bằng chứng và khả năng lỗi riêng. Nó không tự là phép đảo ngược hoàn hảo của bước trước. Không vẽ “rollback tất cả” qua nhiều hệ thống nếu chưa có cơ chế và quyền tương ứng.

## 10. Đặt điểm quan sát và chuyển thành ca kiểm chứng

### 10.1. Đo chờ và sai cấp từ sự kiện đúng nghĩa

Với ca phiếu, các định nghĩa sau là **đề xuất** để xác nhận với chủ sở hữu:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận còn chờ
Sai cấp lần đầu = số phiếu đủ điều kiện định tuyến sai ngay lần đầu
                 / số phiếu đủ điều kiện đã định tuyến lần đầu × 100%
```

Vào hàng đợi ở sau tiền/chứng từ đạt và tác vụ được ghi ở cấp. Bắt đầu xử lý khác duyệt xong. Có thể cần chỉ số riêng cho chờ xác minh/chờ bổ sung; không trộn mốc đó vào chờ tại cấp mà vẫn giữ cùng tên.

Đặt mã quan sát cạnh các bước sơ đồ, chẳng hạn O-QUEUE ở lúc hệ thống tác vụ ghi vào hàng đợi, O-START ở lúc bắt đầu xử lý, O-ROUTE ở cấp thực lần đầu. Cần khóa task/hồ sơ/ý định, dữ kiện/bản quy tắc và mốc nguồn để nối các điểm. Mã này là gợi ý, không phải yêu cầu phải dùng một công cụ log cụ thể.

Cùng đơn vị, múi giờ/chuẩn thời gian và kiểm tra chất lượng mốc trước khi trừ. Khoảng cách trên sơ đồ không là dữ liệu đo; thời gian UI nhận phản hồi cũng không mặc định bằng thời gian tác vụ vào hàng đợi. Mốc âm/bất thường cần xác minh, không tự lấy trị tuyệt đối để báo.

Ví dụ độc lập, hoàn toàn giả lập: Q1 vào hàng đợi 08:00, bắt đầu 08:30 thì chờ đã kết thúc 30 phút; Q2 vào 08:10, xác nhận vẫn chờ lúc 11:00 thì tuổi mở 170 phút, chưa có chờ đã kết thúc. Hồ sơ thiếu mốc và chưa rõ trạng thái phải giữ chưa biết, không tự coi là đang mở hoặc gán 0.

Về sai cấp, phải đối chiếu cấp thực theo cùng dữ kiện/phiên bản với cấp kỳ vọng từ nguồn đúng. Cấp bên gửi dự kiến chưa đủ nếu tác vụ bên nhận khác. Sửa cấp sau không xóa sai đầu. Phiếu thiếu chứng từ vẫn tạo tác vụ là vi phạm điều kiện tiếp nhận riêng cần ghi nhận, dù ngoài mẫu số đủ điều kiện của chỉ số đề xuất.

Ví dụ giả lập độc lập: 10 phiếu đủ điều kiện, 9 đủ log cấp lần đầu, 1 trong 9 sai và 1 phiếu còn thiếu log. Tỷ lệ quan sát là 1/9 ≈ 11.11%; bao phủ log 9/10 = 90%; tỷ lệ sai toàn 10 chưa xác định. Không dùng 1/10 như phiếu thiếu log chắc đúng. Các số này không là ngưỡng chấp nhận. Mẫu số 0 không tự là 0%.

### 10.2. Từ nhánh tới ma trận kiểm chứng

Các dòng dưới là **ca dự kiến**, chưa được thực hiện:

| Mã ca giả lập | Dữ kiện/tình huống | Expected theo nguồn hoặc đề xuất rõ | Nơi quan sát |
|---|---|---|---|
| T-MONEY | 0, thiếu chứng từ | xử lý tiền không hợp lệ trước; không chọn cấp | kết quả kiểm tra, không có tác vụ cấp |
| T-INT | 1.5 đồng, FULL | không là số nguyên dương; không chọn cấp | kiểm tra bên tiếp nhận, tác vụ thực |
| T-MISSING | 12000000, MISSING | trả bổ sung trước cấp | trạng thái hồ sơ và không có tác vụ cấp |
| T-LOW | 19999999, FULL | trưởng bộ phận | dữ kiện, bản quy tắc và cấp thực lần đầu |
| T-EDGE | 20000000, FULL | giám đốc | như trên, không chỉ expected trong tệp ca |
| T-HIGH | 20000001, FULL | giám đốc | cấp thực và tác vụ |
| T-UNKNOWN | 12000000, kết quả xác minh chưa biết | chưa đủ căn cứ chọn cấp; theo cơ chế đã chốt | nguồn/trạng thái chưa biết, tác vụ |
| T-REPLAY | cùng ý định/nội dung gửi lại | không thêm tác vụ ngoài hợp đồng, kết quả có thể nối lại | các lần nhận, khóa ý định, tác vụ thực |
| T-LOST-REPLY | đã ghi tác vụ, mất phản hồi | bên gửi chưa biết rồi xác nhận theo cơ chế, không tạo thêm | log hai bên và tác vụ |
| T-CONFLICT | cùng mã ý định, đổi nội dung | xử lý xung đột theo hợp đồng đã xác nhận | so khớp nội dung, trạng thái và tác động |

Có thể cần ca tiền âm, chuỗi không phải số, dữ kiện thay đổi khi bổ sung, nguồn gián đoạn, hai gửi đồng thời hoặc lỗi ở ranh giới tác động tùy phần ảnh hưởng. Không gọi bảng này là đủ cho mọi kiến trúc. Chi tiết chưa chốt phải có nguồn/quyết định trước khi biến thành expected nghiệm thu; không lấy actual của lần thử để điền expected cho khớp.

Với hoàn tiền, đối chiếu hai ý định, lần gửi trùng, giao dịch nguồn và tổng 500000/còn 400000. Với API, đối chiếu số lần nhận, ba cặp khóa, trạng thái xử lý/tác động và trường hợp E2 tới sau. Tách ca không đến sau hạn khỏi ca đến sai thứ tự; tách cùng khóa khác nội dung khỏi bản gửi trùng giống nhau.

### 10.3. Một lần chạy phải có phiên bản và actual riêng

Mẫu bằng chứng **đề xuất**:

```text
Case/run:
Requirement/rule source and version:
Sequence diagram version:
Contract/data/state-model versions:
Build/configuration/environment:
Input, starting state, real or simulated dependencies:
Expected and independent source:
Observed send/receive/state/effect, with linked evidence:
Correlation across systems and missing links:
Result, limits, issue/next owner:
```

Ghi lại actual, kể cả khi không khớp hoặc chưa đủ dữ liệu. Một mock trả FULL chỉ chứng minh hành vi theo mock ở phạm vi đó, chưa xác nhận nguồn thật có nghĩa FULL. Log cho thấy gửi thành công chưa chứng minh bên nhận đã áp dụng. Không đánh dấu PASS chỉ bằng cách đếm mũi tên trên sơ đồ.

Nếu expected tại 20 triệu đang ghi trưởng bộ phận và actual cũng vậy, PASS đó dựa trên chuẩn sai. Giữ lịch sử, sửa bản ca theo nguồn giám đốc, xử lý bản thực thi và chạy lại phần liên quan; không đổi quy tắc để hợp báo cáo. Sửa sơ đồ chưa đồng nghĩa sửa sản phẩm.

Khi nguồn/hợp đồng/luồng đổi, cập nhật sơ đồ cùng các liên kết chịu ảnh hưởng: quy tắc, dictionary, mô hình trạng thái, điều kiện quy trình, ca, log và hướng dẫn đối soát. Giữ sơ đồ phiên bản đã dùng trong lần thử để còn diễn giải bằng chứng; không thay mọi liên kết lịch sử bằng bản mới nhất.

## 11. Dùng sơ đồ trong Fit-Gap và lựa chọn nhà cung cấp

### 11.1. Fit-Gap: đúng hai phương án CRM

Ca này so sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Sơ đồ có thể mô tả cùng một hành trình cần tích hợp giữa CRM và các hệ thống liên quan, rồi làm rõ mỗi phương án hỗ trợ ở đâu, cần cấu hình/mở rộng ở đâu, và nơi nào chưa có bằng chứng.

Các bên/hành trình cụ thể chưa được đề cho nên phải được trình bày là giả lập/đề xuất. Không tự gán sản phẩm có API hoặc khả năng chống lặp chỉ vì nhóm đã vẽ được mũi tên. Dùng cùng mục tiêu, dữ kiện, điều kiện và mức bằng chứng để so hai phương án.

Một nguyên mẫu do nhóm dựng có thể giúp thử cách phối hợp hoặc cách hiểu. Nó chưa chứng minh CRM-A thực đáp ứng hợp đồng đang vẽ. Cần nguồn/phiên bản/cấu hình và bằng chứng ở ranh giới tương ứng. Chưa có dữ liệu đáp ứng/chi phí thì chưa đủ chọn bên thắng; không đổi nhu cầu để sơ đồ của bên ưa thích trông ít gap hơn.

### 11.2. Nhà cung cấp: ba hồ sơ, độc lập với Fit-Gap

Ca lựa chọn nhà cung cấp có **ba hồ sơ riêng**, không phải ba phương án CRM. Bên chưa chứng minh đủ điều kiện phải bị loại **trước khi chấm điểm**. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 được vào chấm ở lần xét này.

Nếu vẽ tương tác hệ thống tiếp nhận hồ sơ → kiểm tra bằng chứng điều kiện → chấm, đặt nhánh đủ điều kiện trước lời gọi chấm. Không gửi tất cả vào chấm rồi dùng điểm cao bù điều kiện chưa chứng minh. Tên “kiểm tra điều kiện” cũng cần nối tiêu chí/bằng chứng/phiên bản và trách nhiệm xác nhận, không chỉ một boolean không rõ nguồn.

Chưa có điểm/trọng số nên chưa xếp NCC-1 với NCC-3. Nếu cơ chế cho phép bổ sung/xét lại NCC-2, giữ bằng chứng và kết luận lần cũ, mở lần xét mới có lý do/hiệu lực; không viết lại quá khứ như đã đủ từ đầu. Không mang điểm, hồ sơ hoặc kết luận của Fit-Gap sang ca độc lập này.

## 12. Bài tập thực hành

Các đề dùng dữ liệu giả lập. Chỉ thiết kế sơ đồ/bảng và kế hoạch bằng chứng; không gửi giao dịch hoặc replay thật. Làm bài trước khi xem gợi ý ở phần 13.

### Bài 1. Vẽ từ quy tắc và trách nhiệm

Một giao diện gửi phiếu cho hệ thống phiếu; hệ thống phiếu có thể hỏi nguồn chứng từ và yêu cầu hệ thống tác vụ tạo việc duyệt. Quy tắc: tiền phải là số nguyên dương trước; tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Nguồn hiện mới cung cấp hasAttachment; nhóm chưa chứng minh nó có nghĩa đã xác minh đủ. Các dữ kiện thử giả lập:

| Mã | Tiền | Chứng từ |
|---|---|---|
| A1 | 0 | thiếu |
| A2 | 12000000 | MISSING đã xác nhận |
| A3 | 19999999 | FULL đã xác minh |
| A4 | 20000000 | FULL đã xác minh |
| A5 | 12000000 | chỉ biết đã tải tệp, kết quả xác minh chưa biết |

Yêu cầu:

1. Viết thẻ kịch bản từ gửi phiếu tới có tác vụ chờ hoặc có kết quả chưa định tuyến rõ nghĩa. Nêu phần ngoài phạm vi.
2. Chọn các bên tham gia và trách nhiệm, ghi phần nào là phân chia đề xuất.
3. Vẽ các nhánh cần thiết; tên thông điệp phải nói được dữ kiện/kết quả, không chỉ “data” và “OK”.
4. Ghi kết quả kỳ vọng cho A1–A5 và câu hỏi còn thiếu về nguồn. Không vẽ hasAttachment thành FULL như năng lực đã xác nhận.
5. Đặt ít nhất hai điểm quan sát để kiểm chứng cấp thực và mốc chờ; nêu bằng chứng bên nào cần cung cấp.

### Bài 2. Sửa bản nháp gây hiểu nhầm

Một bản nháp giả lập mô tả:

```text
Giao diện gửi phiếu.
Hệ thống phiếu chọn trưởng bộ phận cho tiền <= 20000000.
Chạy song song: tạo tác vụ và kiểm tra chứng từ.
Nguồn chứng từ trả thiếu, nhưng tác vụ đã được tạo.
Giao diện nhận OK và hiển thị Đã duyệt.
```

Một ca tại 20000000/FULL dùng expected trưởng bộ phận, actual trên B1 cũng là trưởng bộ phận và báo PASS.

Chỉ ra lỗi về điều kiện, thứ tự, ngưỡng, ý nghĩa phản hồi và kết luận kiểm thử. Vẽ/viết lại tương tác phù hợp nguồn. Nêu cách giữ báo cáo cũ và bằng chứng cần có để kết luận bản thực thi sau đã sửa. Không thay actual cũ hoặc đổi nguồn quy tắc cho khớp PASS.

### Bài 3. Một tác vụ đã ghi, một bên chưa biết

Giả lập W đã ghi tác vụ T1 cho ý định I1; phản hồi không tới P. UI chỉ biết P chưa xác nhận được kết quả. Cơ chế tra theo I1 được giả định có trong hợp đồng của bài tập.

1. Lập bảng điều P/UI biết và W biết tại thời điểm mất phản hồi.
2. Vẽ đường tra cứu ra T1, cách cập nhật hiểu biết và kết quả hiển thị. Có cần tạo ý định mới để tra không?
3. Nếu tra chưa thấy nhưng nguồn chưa bảo đảm đó là kết luận chắc chưa tạo, nên ghi trạng thái/câu hỏi tiếp theo thế nào?
4. Nêu hai cửa sổ lỗi hoặc ca đồng thời cần kiểm chứng trước khi gọi cơ chế gửi lại là không thêm tác động. Chỉ rõ nơi quan sát, không chỉ cách bấm nút UI.

### Bài 4. Hoàn tiền với bản gửi trùng

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Đặt mã giả lập I-R1/I-R2.

Vẽ sơ đồ khi kết quả I-R2 đã được ghi trước bản gửi trùng; tính tổng hoàn/còn lại. Chỉ ra nơi cần bằng chứng giao dịch tiền, và phần sơ đồ phải bổ sung nếu nguồn tiền đã hoàn nhưng hệ thống hoàn tiền chưa lưu được kết quả. Giải thích vì sao cùng số tiền không đủ nhận diện trùng và vì sao ba lần nhận không đồng nghĩa ba lần hoàn.

### Bài 5. Chuỗi sự kiện và trạng thái xử lý

Nguồn xác nhận thứ tự E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Trong một biến thể lỗi **giả lập riêng**, lần E3 đầu đã được ghi nhận nhưng chưa hoàn tất xử lý khi bản E3 trùng tới.

Yêu cầu:

1. Đếm lần nhận/khóa duy nhất của chuỗi WB001, chỉ ra trùng và sai thứ tự; cuối chuỗi còn thiếu E2 không?
2. Vẽ khối nhận diện bản mới, bản trùng cùng nội dung, trạng thái chưa hoàn tất và cùng khóa khác nội dung. Không mặc định “đã thấy” là “đã xử lý xong”.
3. Nêu thông tin cần có trước khi gọi một sự kiện chưa đến là thất lạc. Phân biệt với bản nhận có mã sự kiện rỗng.
4. Nếu một vận đơn khác WB002 cũng có mã E3, có được gộp nó với (WB001, E3) không? Đây là câu hỏi về phạm vi khóa, không cộng biến thể vào số đếm của chuỗi WB001.
5. Nêu điều kiện còn thiếu để quyết định trạng thái hiện tại sau E2 tới muộn; không tự gán nghĩa giao hàng cho tên mã.

### Bài 6. Đọc sơ đồ cùng chỉ số và tiêu chí độc lập

Các phần dưới độc lập với nhau.

**a. Phép đo.** Q1 vào hàng đợi 08:00, bắt đầu 08:30. Q2 vào 08:10, xác nhận còn chờ lúc báo cáo 11:00. Một tập riêng có 10 phiếu đủ điều kiện, 9 đủ log cấp lần đầu, trong đó 1 sai; phiếu thứ mười chưa xác định cấp thực. Tính chờ/tuổi mở và các tỷ lệ có thể báo, nêu phần chưa biết. Giải thích vì sao khoảng cách dọc trên sơ đồ không cho được những số này.

**b. Fit-Gap.** So sánh đúng hai CRM-A/CRM-B. Nhóm có một sơ đồ và nguyên mẫu do nhóm dựng cho CRM-A, chưa có bằng chứng trên sản phẩm/cấu hình CRM-A thực; dữ liệu đáp ứng/chi phí hai bên chưa đủ. Kết luận được gì và chưa được gì?

**c. Nhà cung cấp.** Ba hồ sơ độc lập với CRM: NCC-1/NCC-3 đã chứng minh đủ điều kiện giả lập, NCC-2 chưa chứng minh một điều kiện bắt buộc. Chưa có điểm/trọng số. Nếu vẽ tương tác tiếp nhận → kiểm tra → chấm, nhánh loại nằm đâu, ai được chấm và có xếp hạng được không?

## 13. Gợi ý tự đối chiếu

Các gợi ý mô tả chuẩn kỳ vọng cho bài tập giả lập, không phải báo cáo kết quả chạy. Bản vẽ khác vẫn phù hợp nếu giữ nguồn, đúng phạm vi và làm rõ các quan hệ cần kiểm chứng.

### 13.1. Đối chiếu Bài 1

Thẻ cần ghi rõ bắt đầu từ ý định gửi, kết thúc ở tác vụ chờ đã được xác nhận hoặc một trạng thái chưa định tuyến có nghĩa; việc duyệt chấp thuận/từ chối chưa thuộc phần này. Các bên có thể như phần 5 hoặc được gộp/tách có lý do. Không tự coi nguồn hasAttachment đã thực hiện trách nhiệm xác minh đủ.

Đường có điều kiện đúng:

```text
Gửi → kiểm tra tiền
  không hợp lệ → xử lý tiền, chưa chọn cấp
  hợp lệ → xác minh chứng từ theo nguồn đủ nghĩa
    MISSING → trả bổ sung, chưa chọn cấp
    UNKNOWN → cơ chế xác minh đã chốt, chưa có căn cứ chọn cấp
    FULL → chọn cấp theo ngưỡng → tạo/tra tác vụ → xác nhận trạng thái chờ
```

| Ca | Expected cần giữ |
|---|---|
| A1 | xử lý tiền không hợp lệ trước, không chọn cấp; không đi vào nhánh trả bổ sung thay cho lỗi tiền |
| A2 | trả bổ sung trước cấp |
| A3 | trưởng bộ phận |
| A4 | giám đốc |
| A5 | chưa biết đủ; upload không đủ căn cứ chọn cấp; cần cơ chế xác minh được xác nhận |

Chi tiết giao diện báo sửa tiền hoặc trạng thái chờ xác minh là phần thiết kế đề xuất cần thống nhất. Quy tắc tiền/chứng từ/ngưỡng là nguồn đã cho. Nếu sơ đồ dùng lời gọi nguồn trả FULL, phải ghi giả định và việc cần chứng minh; không dùng mũi tên đó để lấp khoảng trống nguồn hiện có.

O-ROUTE cần cấp thực lần đầu/tác vụ ở nơi nhận cùng dữ kiện/bản quy tắc. O-QUEUE/O-START cần mốc nguồn ở cùng tác vụ/lần xử lý. Nhãn “đã chuyển” tại UI hoặc cấp P dự kiến không thay các bằng chứng đó.

### 13.2. Đối chiếu Bài 2

Bản nháp có ít nhất các vấn đề sau:

- Chưa kiểm tra tiền là số nguyên dương trước các điều kiện sau.
- Chọn cấp trước khi đủ chứng từ; dùng `par` cho việc có phụ thuộc và tạo tác vụ dù chứng từ thiếu.
- Điều kiện `<= 20000000` cho trưởng bộ phận sai tại biên; đúng là dưới 20000000, còn từ 20000000 thuộc giám đốc khi đủ điều kiện.
- OK chưa nói đã nhận hay đã ghi tác vụ; “Đã duyệt” vượt kết quả tạo tác vụ đang có.
- PASS của B1 dựa trên expected sai nên không chứng minh đúng nghiệp vụ tại 20 triệu.

Viết/vẽ lại theo tiền → chứng từ → cấp → tác vụ, với phản hồi diễn đạt đúng mức xác nhận. Nhánh MISSING dừng trước chọn cấp/tạo tác vụ, UNKNOWN giữ việc xác minh theo phương án được chốt. Người duyệt quyết định ở tương tác khác, không suy từ OK.

Giữ input/expected/actual cũ, bản ca, B1 và kết quả lịch sử; ghi nhận chuẩn cũ sai, tạo bản expected đúng và liên kết nguồn/vấn đề thực thi. Cần bản thực thi sau, môi trường/dữ liệu, actual tại biên và ca liên quan cùng bằng chứng cấp thực; chỉ sửa sơ đồ hoặc tệp expected chưa đủ. Không viết lại báo cáo cũ như từng chạy theo chuẩn mới.

### 13.3. Đối chiếu Bài 3

| Bên | Điều biết trong dữ kiện bài tập | Điều không được suy |
|---|---|---|
| W | T1 đã được ghi cho I1, có trạng thái ở W | P/UI đã nhận được kết quả |
| P | chưa nhận phản hồi đủ để xác nhận kết quả | W chắc chưa tạo T1 |
| UI | P chưa xác nhận kết quả | phiếu chắc thất bại hoặc đã được duyệt |

Đường phù hợp là giữ I1, thông báo chưa xác định đúng nghĩa, tra I1 theo hợp đồng, nhận T1/trạng thái từ W, liên kết rồi cập nhật UI. Không cần một ý định mới chỉ để tra kết quả ý định cũ. Nếu hợp đồng hỗ trợ gửi lại cùng I1 an toàn, có thể thiết kế đường đó có căn cứ; không mặc định mọi lời gọi tạo đều an toàn.

“Tra chưa thấy” chỉ có giá trị theo tính bảo đảm của nguồn/hợp đồng tại thời điểm tra. Nếu chưa chắc, giữ chưa biết và trách nhiệm tra tiếp/đối soát; không tự coi đó là quyền tạo lại với mã mới. Điều kiện thời gian, dừng và chuyển xử lý chưa được cho thì phải ghi câu hỏi/đề xuất.

Các ca có ích: hai lần gửi cùng I1 tới đồng thời; tác vụ đã ghi nhưng kết quả chống lặp/liên kết chưa ghi; mất phản hồi sau tác động; bản tới muộn; cùng I1 khác nội dung. Quan sát tác vụ thực, các lần nhận, khóa và trạng thái ở cả hai bên. Đếm lượt bấm hoặc thấy cùng phản hồi không đủ chứng minh một tác động.

### 13.4. Đối chiếu Bài 4

Tổng đúng 300000 + 200000 = 500000, còn 900000 − 500000 = 400000 đồng. Bản gửi lại vẫn I-R2/cùng nội dung không tạo khoản hoàn thứ ba. Sơ đồ cho kết quả đã ghi có thể như phần 7: đối chiếu I-R2/nội dung, tìm kết quả gắn T-R2 rồi trả kết quả đó, không gọi hoàn thêm.

Phải nối I-R1/I-R2 với giao dịch nguồn, số tiền/trạng thái và số dư đối soát; ba lần nhận có thể chỉ hai ý định/tác động. Cùng tiền không đủ vì hai ý định hợp lệ có thể cùng tiền. Cùng mã nhưng đổi nội dung cũng cần nhánh xung đột, không âm thầm coi replay hợp lệ.

Nếu nguồn đã hoàn nhưng bên R chưa lưu, thêm đường kết quả chưa biết và tra theo định danh có nghĩa tại nguồn, hoặc cơ chế khác có bảo đảm được xác nhận đến nơi tác động. Không lấy việc bảng cục bộ chưa có làm bằng chứng nguồn chưa hoàn. Không thực hiện hoàn thật hoặc tự bù tiền trong bài tập.

### 13.5. Đối chiếu Bài 5

Chuỗi WB001 có bốn lần nhận, ba cặp khóa duy nhất: E1, E3, E2 dưới cùng vận đơn. E3 trùng; E2 tới sau E3 là sai thứ tự theo dữ kiện nguồn. Cuối chuỗi E2 đã có.

Với biến thể E3 đã lưu nhưng chưa xử lý xong, bản E3 trùng phải nối tới cùng sự kiện/trạng thái để tra hoặc tiếp tục theo hợp đồng. Không tạo thêm tác động, nhưng cũng không bỏ mặc phần chưa hoàn tất chỉ vì khóa đã thấy. Cần trạng thái, người/cơ chế tiếp tục và bảo đảm nhất quán ở ranh giới xử lý. Cùng khóa khác nội dung phải đi nhánh xung đột được thống nhất.

Muốn gọi thất lạc, cần biết nguồn thật kỳ vọng sự kiện nào, phạm vi/phiên bản và mốc/hạn đối soát cùng bằng chứng hai bên. Không đủ chỉ vì E2 chưa tới ngay lúc E3 tới. Bản nhận có mã rỗng là lỗi nhận/định danh riêng, không chứng minh sự kiện kỳ vọng không đến.

(WB002, E3) khác (WB001, E3); không chống trùng toàn cục chỉ bằng E3 nếu hợp đồng dùng cặp khóa của bài. Nó không thay số đếm chuỗi WB001. Trạng thái cuối cần mô hình/ngữ nghĩa/thứ tự đã xác nhận; không tự làm lùi vì E2 là bản nhận cuối, cũng không tự đặt nghĩa “đã giao” cho E3.

### 13.6. Đối chiếu Bài 6

**a. Phép đo:** Q1 chờ đã kết thúc 30 phút. Q2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. Tập cấp có tỷ lệ sai quan sát 1/9 × 100% ≈ 11.11%, bao phủ 9/10 × 100% = 90%; tỷ lệ toàn 10 chưa biết. Không gán phiếu thiếu log là đúng, không gán Q2 bằng 0 hoặc trộn tuổi mở vào trung bình chờ đã kết thúc.

Những số đó cần mốc/trạng thái/khóa nguồn. Sơ đồ chỉ quan hệ tương tác, không có tỷ lệ khoảng cách dọc thành số phút. Muốn nói giảm chờ hoặc sai cấp còn cần dữ liệu và cách so sánh phù hợp với cùng định nghĩa; phép tính giả lập không chứng minh giá trị đã đạt.

**b. Fit-Gap:** vẫn là hai CRM. Sơ đồ/nguyên mẫu có thể giúp làm rõ hành trình/ý tưởng, chưa chứng minh năng lực thực của CRM-A. Cần kiểm chứng sản phẩm/cấu hình/phiên bản cùng tiêu chí với CRM-B; giữ phần chưa biết. Chưa đủ dữ liệu để chọn bên thắng hoặc đánh dấu toàn bộ fit.

**c. Nhà cung cấp:** kiểm tra bằng chứng điều kiện trước lời gọi chấm; NCC-2 chưa chứng minh đủ nên bị loại trước chấm, chỉ NCC-1/NCC-3 vào chấm ở lần xét này. Chưa có điểm/trọng số nên chưa xếp hạng hai bên. Giá/điểm không bù điều kiện bắt buộc. Hồ sơ độc lập với CRM; nếu xét lại theo cơ chế cho phép thì giữ nguồn, phiên bản và lịch sử từng lần.

## 14. Những lỗi thường gặp khi vẽ sơ đồ nhiều hệ thống

| Lỗi | Cách làm rõ |
|---|---|
| Một mũi tên Xử lý giao dịch che mọi trách nhiệm | tách bên gửi, bên quyết định, nơi ghi tác động và kết quả cần quan sát |
| Vẽ chi tiết nội bộ bên ngoài chưa được cung cấp | dùng hộp đen và ghi hợp đồng/câu hỏi ở ranh giới |
| Mũi tên chỉ ghi data/OK | đặt tên ý định, khóa/dữ kiện quyết định và mức kết quả xác nhận |
| Coi phản hồi tiếp nhận là hoàn tất hoặc đã duyệt | tách tiếp nhận, tạo tác vụ, bắt đầu và quyết định nghiệp vụ |
| Chọn cấp song song với điều kiện trước | giữ tiền → chứng từ → cấp; chỉ song song khi được phép độc lập |
| Đúng 20 triệu đưa trưởng bộ phận | giữ nguồn từ 20 triệu thuộc giám đốc khi đủ điều kiện |
| Upload thành công tự là FULL | xác nhận nguồn/cơ chế chứng từ đủ, giữ trường hợp chưa biết |
| Timeout tự là không có tác động | vẽ hiểu biết từng bên, tra/gửi lại theo hợp đồng, giữ chưa biết khi cần |
| Retry tạo mã ý định mới hoặc dùng số tiền làm mã | tách ý định, nội dung, lần gọi và tác động; chốt phạm vi/hiệu lực khóa |
| “Kiểm tra rồi tạo” trên hình được coi đã chống đồng thời | yêu cầu cơ chế nhất quán và bằng chứng ở nơi tạo tác động |
| Đã lưu khóa được coi đã hoàn tất tác động | giữ trạng thái xử lý/kết quả và đường tiếp tục/đối soát |
| Một khung hoặc chữ rollback được coi transaction xuyên hệ thống | xác định ranh giới ghi, lỗi từng phần và hành động khắc phục thực |
| Bản nhận sau luôn là trạng thái mới hơn | dùng thứ tự/ngữ nghĩa nguồn và hợp đồng, không suy từ mạng/mã |
| Chưa thấy sự kiện ngay lập tức gọi thất lạc | cần tập kỳ vọng, thời hạn và đối soát nguồn–đích |
| Chỉ có log bên gửi nhưng kết luận bên nhận đã đúng | nối tác vụ/giao dịch/sự kiện và actual ở nguồn chịu trách nhiệm |
| Thấy sơ đồ hợp lý rồi báo ca thử PASS | giữ expected độc lập, thực thi trên bản phù hợp và lưu bằng chứng |
| Thay sơ đồ lịch sử bằng bản mới nhất | giữ phiên bản và liên kết ca/run để giải thích kết quả cũ |

Khi bàn giao một sơ đồ, kèm phạm vi/bản, nguồn quy tắc, giả định, định nghĩa phản hồi/trạng thái, khóa liên kết, nhánh còn hở và cách quan sát. Nhờ đó nhóm có thể lần từ một ý định qua từng ranh giới tới tác động thực, nhận ra chỗ chưa biết và thiết kế ca kiểm chứng phù hợp.
