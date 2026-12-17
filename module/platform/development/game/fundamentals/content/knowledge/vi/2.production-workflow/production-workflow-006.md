# Tổ chức vòng lặp xây dựng, chơi thử, đo lường và cải tiến

> **Trọng tâm bài học:** tổ chức một vòng phát triển đi từ câu hỏi, bản dựng và chơi thử đến bằng chứng cho quyết định cải tiến. **Nguyên tắc cốt lõi:** chỉ giữ, sửa, bỏ hoặc thử tiếp trong phạm vi dữ liệu thực sự hỗ trợ; số lần sửa và bản dựng mới không tự chứng minh nhóm đã học được điều cần biết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển một vấn đề của người chơi thành giả thuyết có điều kiện quan sát và tiêu chí quyết định.
- Chọn phạm vi bản dựng đủ để thử một câu hỏi mà không thêm tính năng làm nhiễu.
- Tổ chức phiên chơi thử nhất quán, phân biệt trợ giúp của người điều phối với hành vi tự thực hiện.
- Tính đúng chỉ số với mẫu số, đơn vị phân tích và thời hạn quan sát được công bố.
- Viết quyết định cải tiến có dấu vết từ bản dựng, dữ liệu và giới hạn của phép thử.

## 1. Một vòng lặp là đơn vị học tập của nhóm

Lập trình viên có thể xem một vòng là sửa mã rồi chạy lại. Nhà thiết kế có thể xem một vòng là sửa luật rồi hỏi người chơi. Hai cách này chưa đủ nếu nhóm không biết đã học được điều gì.

Một vòng khép kín có sáu đầu ra:

1. **Câu hỏi:** điều gì chưa rõ về hành động, cảm nhận hoặc khả năng vận hành của game?
2. **Giả thuyết:** thay đổi nào dự kiến tạo ra ảnh hưởng nào, trong bối cảnh nào?
3. **Bản dựng:** phiên bản có nội dung, thiết bị và cấu hình xác định.
4. **Bằng chứng:** hành vi quan sát được, ghi nhận lỗi, dữ liệu sự kiện và câu trả lời sau phiên.
5. **Diễn giải:** điều dữ liệu thực sự hỗ trợ, cùng các cách giải thích khác còn tồn tại.
6. **Quyết định:** giữ, sửa, bỏ hoặc kiểm chứng tiếp; có người nhận và điều kiện hoàn thành.

Nếu chỉ có bước 3, đó là sản xuất thêm. Nếu chỉ có bước 4 mà không có câu hỏi, nhóm dễ sưu tầm nhận xét không dẫn tới hành động. Nếu có quyết định nhưng không giữ bản dựng và dữ liệu nguồn, vòng sau khó biết đang lặp lại lỗi hay đã thay đổi điều kiện thử.

### 1.1. Phân biệt ba loại kiểm tra

| Loại kiểm tra | Câu hỏi chính | Ví dụ bằng chứng | Không tự chứng minh |
| --- | --- | --- | --- |
| Kiểm thử chức năng | Luật và trạng thái có vận hành đúng đặc tả không? | Đi qua cửa khóa bị từ chối; nhặt một vật chỉ tăng điểm một lần | Người chơi hiểu cửa đang khóa |
| Chơi thử trải nghiệm | Người chơi làm gì, hiểu gì và gặp khó ở đâu? | Người mới đứng trước cửa và không nhận ra cần công tắc | Mã xử lý cửa hoàn toàn không có lỗi |
| Đo hiệu năng | Hệ thống tốn thời gian và tài nguyên ở điều kiện nào? | Thời gian khung hình tăng khi xuất hiện nhiều hạt sáng | Người chơi không thích cơ chế thu thập |

Ba loại này hỗ trợ nhau. Một lỗi chức năng có thể làm người chơi thất bại, từ đó khiến nhóm kết luận sai rằng màn quá khó. Ngược lại, game không crash và chạy đều không bảo đảm mục tiêu được truyền đạt rõ.

**Smoke test** là phép kiểm tra nhanh bản dựng trước khi mời người thử: mở được, nhận input, bắt đầu và kết thúc được một ván, khởi động lại được, không thiếu tài nguyên quan trọng. Nó giúp tránh dùng thời gian của người tham gia để phát hiện lỗi chặn đã có thể tìm nội bộ.

### 1.2. Không đồng nhất vòng lặp với sprint

Một sprint là khung tổ chức thời gian; một vòng kiểm chứng là chuỗi từ câu hỏi tới quyết định. Trong một sprint có thể có nhiều vòng nhỏ. Một câu hỏi khó cũng có thể cần nhiều vòng, nhưng mỗi vòng vẫn phải có kết quả trung gian rõ.

Ví dụ, không cần đợi làm xong cả thế giới 3D để biết người mới có nhận ra nút tương tác hay không. Có thể dựng một phòng, một đối tượng, một thông báo và thử ngay. Ngược lại, nếu muốn biết một lựa chọn còn thú vị sau nhiều phiên, bản thử hai phút không trả lời được câu hỏi dài hạn đó.

## 2. Chọn câu hỏi trước, chọn cách đo sau

Phát biểu “game chưa vui” quá rộng để một nhóm nhỏ hành động. Cần ghi tình huống quan sát được, tác động và điều chưa rõ.

```text
Quan sát: 3 trong 6 người mới bấm vào cửa trước khi thử công tắc.
Tác động: họ mất thời gian thử thao tác không hợp lệ và hỏi người điều phối.
Chưa rõ: họ không thấy công tắc, không hiểu biểu tượng, hay không hiểu quan hệ cửa–công tắc?
Câu hỏi vòng này: ký hiệu hình dạng kèm nhãn ngắn có giúp nhận ra hành động đầu tiên không?
```

Không biến một suy luận thành sự thật. “Người chơi không thấy công tắc” chỉ được xác nhận nếu có bằng chứng phù hợp; việc họ bấm cửa trước có nhiều cách giải thích.

### 2.1. Mẫu giả thuyết có thể kiểm chứng

Dùng cấu trúc:

> Với **nhóm người và điều kiện cụ thể**, khi thay **một yếu tố xác định**, ta dự kiến quan sát **hành vi hoặc kết quả**, đo bằng **quy tắc rõ**, và quyết định theo **ngưỡng đã đặt trước**.

Ví dụ:

> Với người lần đầu chơi bằng chuột trên máy tính, thêm hình tam giác ở công tắc và cửa tương ứng, cùng nhãn “Bật công tắc để mở cửa”, dự kiến giúp ít nhất 5/6 người chọn công tắc ngay ở thao tác mục tiêu đầu tiên mà không được nhắc. Ngưỡng 5/6 là gate nội bộ của phép thử nhỏ, không phải chuẩn phổ quát hoặc bằng chứng thống kê cho toàn bộ người chơi.

Giả thuyết này còn thiếu điều kiện nếu chưa quy định “thao tác mục tiêu đầu tiên” là gì. Trong bài, đó là lần nhấn đầu tiên vào một trong ba đối tượng tương tác trong màn: công tắc, cửa hoặc đom đóm. Di chuột, nhấn vùng trống và chọn nút bắt đầu không tính. Phải ghi rõ quy tắc để hai người quan sát không đếm khác nhau.

### 2.2. Ưu tiên theo tác động và độ bất định

Không phải nhận xét nào cũng cần một vòng riêng. Chia việc thành:

- **Lỗi chặn đã tái hiện:** crash, mất tiến trình, không hoàn thành được vì luật sai. Sửa và kiểm thử hồi quy trước; không cần thử xem người chơi “có thích lỗi” hay không.
- **Vấn đề trải nghiệm có bằng chứng nhưng nguyên nhân chưa rõ:** cần phép thử tập trung.
- **Ý tưởng mở rộng:** đưa vào danh sách chờ; chỉ ưu tiên nếu phục vụ mục tiêu của vòng hiện tại.
- **Sở thích riêng của người tham gia:** ghi lại cùng bối cảnh, không tự biến thành yêu cầu chung.

Một lỗi nghiêm trọng ảnh hưởng ít phiên vẫn có thể quan trọng hơn một bất tiện phổ biến. Không dùng một điểm số gộp để che mất trường hợp mất dữ liệu hoặc loại trừ một nhóm người chơi.

### 2.3. Định nghĩa trước điều gì sẽ làm ta đổi ý

Trước khi sửa, ghi cả kết quả có thể bác bỏ ý tưởng:

- Nếu hành động đầu tiên đúng hơn nhưng số người hoàn thành giảm, cần xem thay đổi có che thông tin khác không.
- Nếu người thử đọc đúng nhãn nhưng vẫn không bấm được, vấn đề có thể ở vùng tương tác hoặc điều khiển.
- Nếu cả hai bản đều lỗi nhận input trên cùng thiết bị, chưa thể dùng lượt đó để so độ dễ hiểu của nhãn.
- Nếu kết quả không rõ, phép thử tiếp theo phải thu hẹp nguyên nhân, không chỉ hỏi thêm “bạn thấy sao?”.

## 3. Xây một lát cắt đủ để trả lời

**Lát cắt thử nghiệm** là phần nhỏ nhưng đi hết đường người chơi cần trải qua để lộ ra vấn đề. Nó không nhất thiết là bản đại diện chất lượng phát hành.

Để thử hướng dẫn mở cửa, lát cắt có thể gồm:

- Màn bắt đầu và thao tác vào ván.
- Một công tắc, một cửa, một mục tiêu thu thập.
- Trạng thái khóa/mở có phản hồi nhất quán.
- Kết thúc thắng và nút bắt đầu lại.
- Ghi nhận thao tác mục tiêu và kết quả phiên.

Không cần thêm nhiệm vụ phụ, nhiều vật phẩm hoặc hệ thống trực tuyến. Tuy nhiên, không được cắt bỏ phản hồi thiết yếu rồi kết luận người chơi không hiểu cơ chế. “Tối thiểu” là tối thiểu để phép thử có ý nghĩa, không phải tối thiểu số dòng mã.

### 3.1. Phiếu bản dựng

Mỗi bản dùng trong thử phải có một nhận diện không nhập nhằng:

| Trường | Ví dụ học tập |
| --- | --- |
| Mã bản dựng | `CF-0.2.0-labels` |
| Câu hỏi | Người mới có nhận ra công tắc là hành động đầu tiên không? |
| Thay đổi chủ đích | Thêm hình dạng tương ứng và nhãn chỉ dẫn |
| Phần giữ nguyên | Luật, bố trí đối tượng, giới hạn 120 giây, kích thước vùng bấm |
| Thiết bị | Máy tính dùng chuột; cùng độ phân giải đã chọn trong kế hoạch |
| Nội dung | Một màn, một trạng thái bắt đầu cố định |
| Lỗi đã biết | Ghi cụ thể hoặc “chưa phát hiện trong smoke test”, không ghi “không có lỗi” |
| Bằng chứng nội bộ | Ca mở cửa, thu thập, kết thúc, bắt đầu lại đều đạt |

Giữ phiên bản đã thử. Nếu cập nhật bản dựng giữa buổi, những phiên sau phải mang mã mới; không gộp như cùng điều kiện.

### 3.2. Hạn chế thay đổi đồng thời

Thay nhãn, đổi vị trí cửa, tăng thời gian và sửa camera cùng lúc có thể giúp nhiều người hoàn thành hơn, nhưng không xác định được yếu tố nào gây ra khác biệt. Nếu nhóm cố ý thử một gói thay đổi, hãy gọi đó là **đánh giá gói**, không báo rằng riêng nhãn đã hiệu quả.

Không phải lúc nào cũng cần cô lập đúng một biến. Một thay đổi thiết kế đôi khi chỉ có ý nghĩa khi gồm cả chữ và biểu tượng. Điều cần thiết là mô tả chính xác đơn vị thay đổi và giới hạn kết luận.

### 3.3. Vòng kiểm chứng đi qua nhiều chuyên môn

```mermaid
flowchart TD
    A["Ghi vấn đề và câu hỏi"] --> B["Chốt giả thuyết và gate"]
    B --> C["Xây lát cắt có mã bản dựng"]
    C --> D["Smoke test luật và dữ liệu"]
    D --> E{"Đủ điều kiện thử?"}
    E -->|"Chưa"| C
    E -->|"Đủ"| F["Chơi thử theo kịch bản"]
    F --> G["Đối chiếu log và quan sát"]
    G --> H["Phân tích trong giới hạn bằng chứng"]
    H --> I["Giữ, sửa, bỏ hoặc thử tiếp"]
    I --> A
```

Ở mỗi nút, lập trình viên, thiết kế, hình ảnh và âm thanh có thể cùng tham gia. Ví dụ, biểu tượng đủ rõ nhưng tiếng báo thành công lại phát khi hành động bị từ chối sẽ tạo phản hồi mâu thuẫn. Nhóm phải kiểm tra cả chuỗi, không chỉ từng phần riêng.

## 4. Chơi thử để quan sát, không để hướng người chơi tới đáp án

Chọn người phù hợp với câu hỏi. Thử khả năng học lần đầu cần người chưa biết luật của màn. Thử độ sâu ở lần chơi thứ mười cần người đã có thời gian học. Không thể thay hai nhóm này cho nhau mà giữ nguyên cách diễn giải.

### 4.1. Kịch bản điều phối tối thiểu

1. Giới thiệu đây là phép thử sản phẩm, không phải bài kiểm tra năng lực người tham gia.
2. Nói rõ thời lượng, dữ liệu ghi nhận và việc họ có thể dừng; chỉ ghi âm/hình khi đã được đồng ý phù hợp.
3. Đưa đúng nhiệm vụ bằng cùng câu chữ: “Bạn hãy thử hoàn thành màn này bằng cách bạn thấy hợp lý.”
4. Cho họ bắt đầu từ trạng thái đã quy định, không chỉ tay vào công tắc.
5. Quan sát thao tác và ghi thời điểm; không sửa lời giải giữa chừng.
6. Nếu buộc phải trợ giúp, ghi lần trợ giúp trước khi tiếp tục và không gọi lượt đó là hoàn thành độc lập.
7. Sau phiên, hỏi về một tình huống cụ thể: “Lúc cửa chưa mở, bạn nghĩ cần làm gì?”
8. Kết thúc đúng thời hạn, lưu trạng thái phiên và kiểm tra log có đủ trước người tiếp theo.

Câu “Bạn có thấy cái công tắc này không?” vừa chỉ vị trí vừa gợi đáp án. Câu “Bạn đang muốn làm gì ở đây?” ít dẫn dắt hơn, nhưng vẫn có thể làm người chơi đổi cách tiếp cận. Ghi lại can thiệp thay vì xem người điều phối là vô hình.

### 4.2. Think-aloud và im lặng quan sát

Yêu cầu nói suy nghĩ thành lời giúp biết người chơi hiểu gì, nhưng cũng có thể làm chậm thao tác và thay đổi mức tập trung. Nếu mục tiêu là đo thời gian phản ứng tự nhiên, không trộn phiên think-aloud với phiên im lặng rồi so trực tiếp thời gian.

Có thể tách hai đợt:

- Đợt khám phá dùng think-aloud để tìm nguyên nhân có khả năng.
- Đợt xác nhận dùng kịch bản nhất quán và hỏi lại sau phiên.

Không yêu cầu người tham gia giải thích mọi hành động trong một game cần phản ứng nhanh rồi kết luận nhịp chơi quá chậm.

### 4.3. Quan sát khác đề xuất sửa

Ghi ba cột riêng:

| Quan sát | Cách hiểu cần kiểm chứng | Hành động có thể thử |
| --- | --- | --- |
| Người chơi bấm cửa ba lần trước khi bấm công tắc | Họ chưa nhận ra quan hệ giữa hai đối tượng | Thêm ký hiệu tương ứng |
| Người chơi đọc nhãn đúng nhưng nhấn trượt | Vùng bấm hoặc tỷ lệ giao diện có thể không phù hợp | Đo vùng tương tác, thử thiết bị khác trong vòng riêng |
| Người chơi hoàn thành nhưng nói không biết vì sao thắng | Điều kiện thắng hoặc phản hồi kết thúc chưa rõ | Đặt câu hỏi sau phiên và xem lại sự kiện kết thúc |

Một đề xuất như “thêm mũi tên” là giải pháp của người góp ý. Vấn đề có thể là thông tin bị che; mũi tên chỉ là một phương án. Nhóm nên giữ bằng chứng gốc để có thể chọn phương án khác.

## 5. Đo lường với mẫu số và phạm vi rõ ràng

### 5.1. Đơn vị phân tích

Trước khi tính tỷ lệ, chọn đang đếm **người**, **phiên** hay **lượt thử**:

- Một người chơi ba lần không phải ba người mới độc lập.
- Một phiên gửi lại log không phải hai phiên.
- Một ván có nhiều lần bấm cửa không phải nhiều cơ hội độc lập để học luật lần đầu.

Với câu hỏi lần đầu, có thể lấy một phiên đầu tiên hợp lệ của mỗi người. Nếu theo dõi học qua nhiều lần, giữ thứ tự lượt thử và báo riêng kết quả theo lượt.

Mã `participant_id` trong ví dụ là mã nghiên cứu giả danh, không cần tên thật hoặc địa chỉ liên hệ trong log game. Chỉ thu những trường phục vụ câu hỏi, giới hạn người được truy cập và xác định khi nào xóa dữ liệu thô.

### 5.2. Tách chỉ số kết quả, chẩn đoán và rào chắn

| Nhóm | Chỉ số ví dụ | Cách dùng |
| --- | --- | --- |
| Kết quả chính | Số người chọn công tắc ở thao tác mục tiêu đầu tiên / số người mới được quan sát hợp lệ | Kiểm tra câu hỏi trọng tâm |
| Chẩn đoán | Số lần bấm cửa khi khóa; lời giải thích sau phiên | Tìm nguyên nhân, không thay thế kết quả chính |
| Rào chắn | Hoàn thành trong 120 giây; không crash; nhặt vật không bị lặp | Không chấp nhận cải tiến một mặt bằng cách làm hỏng mặt khác |

Không chọn một chỉ số chỉ vì công cụ có sẵn. Nếu câu hỏi là nhận biết hành động đầu tiên, tổng thời gian chơi dài hơn có thể nghĩa là quan tâm, bối rối hoặc bỏ máy. Nó không phải bằng chứng trực tiếp cho mức rõ ràng của hướng dẫn.

### 5.3. Thời gian và những phiên không hoàn thành

Phải xác định đồng hồ bắt đầu khi nào. Trong ví dụ, bắt đầu lúc màn đã nhận điều khiển, không gồm tải trang. Thời gian hoàn thành là lúc trạng thái chuyển sang thắng, không phải lúc hoạt ảnh thắng chạy xong.

Một người bị dừng ở mốc 120 giây mà chưa thắng **không có thời gian hoàn thành bằng 120 giây**. Ta chỉ biết họ chưa hoàn thành trong khoảng quan sát. Báo riêng trạng thái `time_limit`; không đưa 120 vào trung vị thời gian thắng rồi gọi đó là trung vị hoàn thành.

Có thể báo đồng thời:

- Tỷ lệ thắng trong thời hạn trên toàn bộ phiên hợp lệ.
- Trung vị thời gian của **những phiên thắng**, ghi rõ mẫu số nhỏ hơn.
- Số phiên giới hạn thời gian, dừng tự nguyện hoặc gặp lỗi.

Trung vị thời gian của nhóm thắng có thể giảm chỉ vì những người chậm không còn thắng. Vì vậy không đọc nó tách khỏi tỷ lệ hoàn thành.

### 5.4. Dữ liệu sự kiện và bản tổng hợp

Một sơ đồ log nhỏ có thể gồm:

```json
{
  "event_id": "E-0007",
  "build_id": "CF-0.2.0-labels",
  "participant_id": "B03",
  "session_id": "S-B03-first",
  "attempt_index": 1,
  "event_name": "target_action",
  "elapsed_ms": 18300,
  "target": "switch",
  "accepted": true,
  "assistance_before_event": false
}
```

Đây là hình dạng dữ liệu minh họa, không phải yêu cầu tích hợp một dịch vụ phân tích cụ thể. `elapsed_ms` dùng thời gian tăng đơn điệu trong phiên; không lấy hiệu hai đồng hồ của hai thiết bị để suy ra độ trễ nếu chúng chưa được đồng bộ thích hợp.

Khi dựng bản tổng hợp, cần đối chiếu:

- Có đúng một `session_started` và một kết quả kết thúc hợp lệ không?
- `event_id` có bị gửi trùng không?
- `build_id` có khớp bản đang quan sát không?
- Sự kiện đến muộn có bị xếp nhầm sang phiên sau không?
- Có trợ giúp trước hành động được chấm không?
- Đã loại khỏi tập đo vì lý do gì, và lý do có được chốt trước khi xem kết quả không?

Không âm thầm bỏ những người thất bại để làm đẹp tỷ lệ. Một lỗi bản dựng khiến phiên không trả lời được giả thuyết vẫn là kết quả vận hành cần báo, dù phiên đó không được đưa vào một chỉ số trải nghiệm hẹp.

## 6. Ví dụ hoàn chỉnh: vòng cải tiến “Cầu Đom Đóm”

Các bản dựng, người thử và số liệu dưới đây **hoàn toàn giả định cho bài học**. Đây là gói thiết kế phép thử và công cụ phân tích tự chứa, không phải báo cáo về game đã phát hành.

### 6.1. Luật và câu hỏi

Màn nhỏ có ba đối tượng tương tác: công tắc, cửa và đom đóm ở sau cửa.

- Khi bắt đầu, công tắc tắt, cửa khóa, đom đóm chưa được thu thập.
- Bấm công tắc bật nó và mở cửa; bấm lại không đảo trạng thái trong bản thử này.
- Bấm cửa khi khóa chỉ hiện phản hồi từ chối, không kết thúc ván.
- Khi cửa mở, bấm cửa đưa nhân vật qua cầu.
- Chỉ sau khi qua cầu, bấm đom đóm mới thu thập và thắng.
- Sau thắng, input mục tiêu không được cấp thêm kết quả; bắt đầu lại tạo ván mới.
- Giới hạn quan sát là 120 giây, không phải luật thua của game; người điều phối kết thúc phiên nếu hết thời gian.

**Bản A `CF-0.1.0-colour`:** công tắc và cửa chỉ dùng màu tương ứng để biểu thị liên hệ.

**Bản B `CF-0.2.0-labels`:** giữ luật và bố trí, thêm hình tam giác tương ứng ở hai đối tượng và nhãn “Bật công tắc để mở cửa”. Đây là một gói chữ và hình dạng, không phải phép thử riêng tác dụng của từng thành phần.

Câu hỏi vòng này: gói B có đủ rõ để tiếp tục phát triển nguyên mẫu cho người mới dùng chuột không? Việc thêm tín hiệu ngoài màu cũng giúp tránh đặt thông tin thiết yếu hoàn toàn lên khả năng phân biệt màu; một buổi thử nhỏ không xác nhận được mọi nhu cầu tiếp cận.

### 6.2. Kế hoạch và gate trước khi xem dữ liệu

| Mục | Quy định của phép thử |
| --- | --- |
| Người tham gia | Hai nhóm khác nhau, mỗi nhóm 6 người lần đầu chơi màn; không coi đây là mẫu đại diện dân số |
| Mỗi người | Một phiên đầu tiên; không dùng người đã xem bản A làm người mới của B |
| Thiết bị | Cùng cấu hình mục tiêu, chuột, cùng kích thước cửa sổ |
| Thao tác đầu đúng | Lần nhấn đối tượng mục tiêu đầu tiên là công tắc, trước mọi trợ giúp |
| Gate chính của B | Ít nhất 5/6 người có thao tác đầu đúng, không trợ giúp trước đó |
| Rào chắn hoàn thành | Ít nhất 4/6 người thắng trong 120 giây mà không được trợ giúp |
| Rào chắn kỹ thuật | Không crash; các ca luật khóa cửa, cấp thắng một lần và bắt đầu lại phải đạt |
| Nếu không đạt | Không mở rộng màn; phân loại lỗi hiểu, lỗi input và lỗi chức năng trước khi chọn vòng tiếp |

Hai nhóm nhỏ khác nhau không tạo ra kết luận nhân quả chắc chắn. Kết quả phục vụ một quyết định nguyên mẫu có rủi ro giới hạn. Muốn quy kết tác dụng hoặc ước lượng tỷ lệ cho một quần thể lớn hơn cần thiết kế nghiên cứu, phân nhóm và cỡ mẫu phù hợp hơn.

### 6.3. Dữ liệu tổng hợp theo phiên

`first_ok=1` nghĩa là thao tác đầu đúng theo quy tắc trên. `assisted=1` nghĩa là có trợ giúp ở bất kỳ thời điểm nào; trong dữ liệu này, các lượt có trợ giúp đều không được tính là hoàn thành độc lập. `elapsed_s` của `time_limit` là thời lượng quan sát, không phải thời gian hoàn thành.

```csv
build,participant,session,first_ok,outcome,assisted,elapsed_s,locked_clicks
A,A01,S-A01,1,won,0,68,0
A,A02,S-A02,0,won,1,92,1
A,A03,S-A03,1,won,0,84,0
A,A04,S-A04,0,time_limit,1,120,2
A,A05,S-A05,0,time_limit,0,120,2
A,A06,S-A06,1,won,0,108,1
B,B01,S-B01,1,won,0,56,0
B,B02,S-B02,1,won,0,64,0
B,B03,S-B03,1,won,0,72,0
B,B04,S-B04,0,time_limit,1,120,2
B,B05,S-B05,1,won,0,80,0
B,B06,S-B06,1,won,0,88,1
```

Trước khi tính, người quan sát đối chiếu log và ghi chú để xác nhận không có crash hoặc thiếu phiên. Không lấy bảng tổng hợp này làm bằng chứng rằng hệ thống ghi sự kiện thật đã được triển khai đúng; đó là một bước kiểm chứng riêng.

### 6.4. Công cụ phân tích JavaScript tự chứa

Đoạn mã dưới chạy bằng Node.js, không cần gói ngoài. Nó dùng dữ liệu đã tổng hợp theo phiên, chủ động từ chối phiên trùng và một số giá trị không hợp lệ thay vì tự gộp chúng. Đây không phải trình đọc CSV tổng quát hoặc thay thế công cụ kiểm soát chất lượng log thô.

```javascript
"use strict";

const rows = [
  ["A", "A01", "S-A01", 1, "won",        0, 68,  0],
  ["A", "A02", "S-A02", 0, "won",        1, 92,  1],
  ["A", "A03", "S-A03", 1, "won",        0, 84,  0],
  ["A", "A04", "S-A04", 0, "time_limit", 1, 120, 2],
  ["A", "A05", "S-A05", 0, "time_limit", 0, 120, 2],
  ["A", "A06", "S-A06", 1, "won",        0, 108, 1],
  ["B", "B01", "S-B01", 1, "won",        0, 56,  0],
  ["B", "B02", "S-B02", 1, "won",        0, 64,  0],
  ["B", "B03", "S-B03", 1, "won",        0, 72,  0],
  ["B", "B04", "S-B04", 0, "time_limit", 1, 120, 2],
  ["B", "B05", "S-B05", 1, "won",        0, 80,  0],
  ["B", "B06", "S-B06", 1, "won",        0, 88,  1]
].map(([build, participant, session, firstOk, outcome,
        assisted, elapsedS, lockedClicks]) => ({
  build, participant, session, firstOk, outcome,
  assisted, elapsedS, lockedClicks
}));

function validate(input) {
  if (!Array.isArray(input) || input.length === 0) {
    throw new Error("Cần ít nhất một phiên để phân tích.");
  }
  const sessions = new Set();
  const participants = new Set();
  for (const r of input) {
    if (!["A", "B"].includes(r.build) ||
        typeof r.session !== "string" || r.session.length === 0 ||
        typeof r.participant !== "string" || r.participant.length === 0 ||
        ![0, 1].includes(r.firstOk) || ![0, 1].includes(r.assisted) ||
        !["won", "time_limit"].includes(r.outcome) ||
        !Number.isFinite(r.elapsedS) || r.elapsedS <= 0 || r.elapsedS > 120 ||
        !Number.isInteger(r.lockedClicks) || r.lockedClicks < 0) {
      throw new Error("Phiên có giá trị ngoài hợp đồng của phép thử.");
    }
    if (r.outcome === "time_limit" && r.elapsedS !== 120) {
      throw new Error("Phiên hết hạn phải ghi đủ cửa sổ 120 giây.");
    }
    if (sessions.has(r.session) || participants.has(r.participant)) {
      throw new Error("Trùng phiên hoặc trùng người trong phép thử lần đầu.");
    }
    sessions.add(r.session);
    participants.add(r.participant);
  }
}

function median(values) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function summarize(input) {
  validate(input);
  return ["A", "B"].map(build => {
    const group = input.filter(r => r.build === build);
    const n = group.length;
    const won = group.filter(r => r.outcome === "won");
    const unassisted = won.filter(r => r.assisted === 0);
    const first = group.filter(r => r.firstOk === 1).length;
    return {
      build,
      sessions: n,
      firstCorrect: first,
      firstCorrectRate: n === 0 ? null : first / n,
      completedWithinWindow: won.length,
      completedWithoutHelp: unassisted.length,
      unassistedRate: n === 0 ? null : unassisted.length / n,
      timeLimited: group.filter(r => r.outcome === "time_limit").length,
      medianCompletedS: median(won.map(r => r.elapsedS)),
      medianCompletedN: won.length,
      lockedClicks: group.reduce((sum, r) => sum + r.lockedClicks, 0)
    };
  });
}

const report = summarize(rows);
console.log(JSON.stringify(report, null, 2));
const b = report.find(r => r.build === "B");
const behaviorGate = b.sessions === 6 &&
  b.firstCorrect >= 5 && b.completedWithoutHelp >= 4;
console.log("Gate hành vi:", behaviorGate ? "PASS" : "FAIL");
console.log("Gate kỹ thuật phải được đối chiếu riêng với biên bản kiểm thử.");
```

`firstOk` đã được người tổng hợp chấm theo thời điểm trợ giúp, không suy từ trường `assisted` cuối phiên. Một người có thể hành động đầu đúng rồi cần trợ giúp về sau; thiết kế dữ liệu chi tiết cần giữ được thứ tự đó. Công cụ không khẳng định sự thật của nhãn chấm, vì vậy vẫn cần đối chiếu với ghi nhận gốc.

### 6.5. Kết quả có thể kiểm tra bằng tay

| Chỉ số | A | B | Cách đọc đúng |
| --- | --- | --- | --- |
| Thao tác đầu đúng | 3/6 = 50% | 5/6 ≈ 83,3% | Khác nhau trong hai nhóm nhỏ của phép thử |
| Thắng trong cửa sổ quan sát | 4/6 | 5/6 | Có cả phiên được trợ giúp |
| Thắng không trợ giúp | 3/6 = 50% | 5/6 ≈ 83,3% | Chỉ số rào chắn đã chốt |
| Bị dừng vì thời hạn | 2 | 1 | Không gán thời gian thắng 120 giây |
| Trung vị thời gian của phiên thắng | 88 giây, n = 4 | 72 giây, n = 5 | Không phải trung vị của mọi người tham gia |
| Tổng lần nhấn cửa khi khóa | 6 | 3 | Chỉ báo chẩn đoán, không phải 6 và 3 người khác nhau |

Đối chiếu gate của B: thao tác đầu đúng 5/6 đạt; thắng độc lập 5/6 vượt mức 4/6. Giả sử biên bản smoke test và kiểm thử hồi quy của đúng bản B không có lỗi chặn, nhóm có đủ căn cứ **giữ gói B cho vòng nguyên mẫu tiếp theo**.

Không được báo “thay nhãn chắc chắn tăng tỷ lệ thành công thêm 33,3% cho mọi người”. Chênh lệch quan sát là khoảng **33,3 điểm phần trăm**, không phải kết luận nhân quả hoặc ước lượng tin cậy cho mọi người chơi. Cũng không tách riêng tác dụng nhãn khỏi hình tam giác vì cả hai được thêm cùng nhau.

### 6.6. Quyết định và nhánh ngoại lệ

```text
DECISION ID: CF-D02
BUILD: CF-0.2.0-labels
QUESTION: Người mới dùng chuột có nhận ra thao tác mở đầu không?
EVIDENCE: 5/6 thao tác đầu đúng; 5/6 thắng không trợ giúp; 1 phiên time_limit.
DECISION: Giữ gói chữ + hình dạng trong nguyên mẫu một màn.
LIMIT: Chưa kiểm chứng cảm ứng, nhóm người có nhu cầu tiếp cận khác, hoặc học dài hạn.
NEXT: Xem lại ghi chú B04 để phân biệt khó đọc với khó bấm; không tự thêm màn.
ACCEPTANCE: Giữ gate luật cửa, thắng một lần và bắt đầu lại khi sửa tiếp.
```

Các nhánh cần xử lý riêng:

- **B04 đọc đúng nhãn nhưng nhấn trượt:** lập vòng thử vùng bấm; không sửa luật chỉ vì chưa thắng.
- **B04 không phân biệt được biểu tượng:** kiểm tra kích thước, tương phản, ngữ cảnh và nhu cầu cụ thể. Một biểu tượng bổ sung không tự bảo đảm tiếp cận.
- **Bản B crash ở một phiên:** báo crash là lỗi chặn; không công bố đạt toàn bộ gate chỉ vì chỉ số hành vi đẹp.
- **Log thiếu kết thúc nhưng quan sát có thắng:** không tự đoán thời gian; điều tra dữ liệu và đánh dấu thiếu. Nêu rõ chỉ số nào vẫn có thể tính và chỉ số nào chưa thể chốt.
- **Hết người thử mới:** có thể dùng người cũ để điều tra lỗi hoặc học qua nhiều lần, nhưng không gọi họ là nhóm xác nhận lần đầu độc lập.

### 6.7. Vì sao chọn cách tổ chức này?

1. **Một câu hỏi hẹp** giúp chọn bản dựng nhỏ nhưng vẫn có đường đi đầu-cuối.
2. **Gate đặt trước** giảm nguy cơ chọn chỉ số thuận lợi sau khi nhìn dữ liệu.
3. **Đánh dấu trợ giúp và time-limit** bảo vệ ý nghĩa của hoàn thành độc lập và thời gian thắng.
4. **Giữ cả log lẫn ghi chú** giúp phân biệt hiểu sai hướng dẫn với lỗi thao tác.
5. **Quyết định có giới hạn** cho phép tiến thêm mà không giả vờ đã chứng minh chất lượng phát hành.

## 7. Chọn cải tiến tiếp theo mà không mất dấu vết

Sau buổi thử, đừng biến mọi câu nói thành một thẻ việc. Gom theo vấn đề, giữ ví dụ gốc và ưu tiên tác động.

Một thẻ cải tiến có thể viết:

```text
VẤN ĐỀ: Một người hiểu đúng hành động nhưng nhấn ngoài vùng công tắc.
BẰNG CHỨNG: Ghi chú B04 và vị trí con trỏ trong phiên đã được phép ghi.
GIẢ THUYẾT TIẾP: Vùng tương tác nhỏ hơn hình nhìn thấy gây nhấn trượt.
THAY ĐỔI: Đối chiếu vùng nhận input với hình và thử một kích thước lớn hơn.
KHÔNG THAY: Luật mở cửa, mục tiêu, nhãn và giới hạn quan sát.
KIỂM TRA: Click ở tâm, mép, ngoài vùng; không để hai mục tiêu chồng vùng.
```

Không viết “cải thiện UX” rồi coi việc đổi màu nút là hoàn thành. Tiêu chí cần cho người nhận biết khi nào sửa xong và bằng chứng nào cho thấy nó không làm hỏng phần khác.

### 7.1. Đóng vòng trước khi mở vòng mới

Một vòng có thể đóng với kết quả **chưa đủ bằng chứng**, nếu nhóm đã biết vì sao và phép thử tiếp cần thay đổi điều gì. Không phải vòng nào cũng phải chứng minh ý tưởng ban đầu đúng.

Bộ hồ sơ đóng vòng nên giữ:

- Câu hỏi và giả thuyết của đúng phiên bản.
- Bản dựng, thiết bị, cấu hình và kịch bản.
- Số người/phiên đã bắt đầu, hoàn tất, bị dừng hoặc gặp lỗi.
- Dữ liệu và cách tính; lý do loại trừ nếu có.
- Quan sát chính, cách diễn giải và cách giải thích thay thế.
- Quyết định, việc tiếp theo và những điều chưa được kết luận.

### 7.2. Đừng sửa một mặt rồi quên kiểm tra hồi quy

Tăng vùng bấm có thể khiến mục tiêu khác bị che. Thêm âm thanh có thể khó chịu khi hành động bị lặp nhanh. Tắt hiệu ứng để tăng tốc có thể làm mất phản hồi nhặt vật.

Giữ một tập ca ngắn có giá trị lâu dài:

- Từ chối hành động khi điều kiện chưa đủ.
- Xử lý đúng trường hợp biên.
- Chỉ cấp một kết quả cho một sự kiện hợp lệ.
- Kết thúc ván không tiếp tục thay đổi luật ngoài ý muốn.
- Bắt đầu lại khôi phục trạng thái quy định.

Đây là bảo vệ tính ổn định, không phải lý do để trì hoãn mọi thử nghiệm cho tới khi game hoàn hảo.

### 7.3. Khi vấn đề là hiệu năng

Nếu phản hồi chậm, đo trên thiết bị đích và tình huống tái hiện. Tách thời gian khung hình, công việc script, vật lý và phần hiển thị thay vì đoán “vòng lặp nhiều quá”. Công cụ profiler của engine giúp tìm đoạn tăng chi phí; phạm vi inclusive và self có ý nghĩa khác nhau khi hàm gọi hàm khác.

Một lần đo với profiler bật có thể tự tạo thêm chi phí. Ghi rõ cách đo và xác nhận lại trải nghiệm ở bản phù hợp với điều kiện đích. Không lấy một mẫu khung hình đơn lẻ để kết luận game luôn mượt, cũng không lấy FPS trung bình để che những lần khựng gây mất thao tác.

Nếu mục tiêu là 30 khung hình/giây, ngân sách lý tưởng tương ứng khoảng 33,3 ms/khung. Đây là quan hệ số học để đặt mốc quan sát, không bảo đảm mọi khung 33,3 ms đều cho cảm giác điều khiển tốt. Độ trễ input và cách phân bố thời gian còn cần xem riêng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Xây nhiều tính năng rồi hỏi “có vui không?” | Không biết phần nào tạo ra nhận xét, khó chọn việc tiếp | Chốt câu hỏi và lát cắt trước khi xây |
| Người điều phối nhắc nhưng vẫn tính là tự hoàn thành | Tỷ lệ che mất khó khăn học lần đầu | Ghi trợ giúp theo thời điểm, báo riêng hoàn thành độc lập |
| Gộp ba lượt của một người thành ba người mới | Phóng đại số quan sát và bỏ qua hiệu ứng học | Giữ mã người và chỉ số lượt, phân tích đúng đơn vị |
| Đổi bản dựng giữa buổi nhưng giữ một mã | Không biết phiên nào dùng thay đổi nào | Tạo mã bản dựng mới và tách kết quả |
| Bỏ người thất bại khi tính thời gian mà không nói | Trung vị đẹp lên dù trải nghiệm có thể tệ hơn | Báo cả tỷ lệ hoàn thành và mẫu số của trung vị |
| Sửa theo giải pháp người thử đề xuất mà không giữ vấn đề | Tối ưu một lời khuyên thay vì nguyên nhân thực | Lưu quan sát, giả thuyết nguyên nhân và phương án riêng |
| Thấy nhấn cửa ít hơn nên kết luận game thú vị hơn | Nhầm chỉ số chẩn đoán với trải nghiệm tổng thể | Chỉ kết luận về hành vi được đo; thử câu hỏi thú vị bằng phép thử riêng |

## Bài thực hành

### Bài 1. Viết lại một đề bài đo quá rộng

Một nhóm ghi: “Bản mới cần giữ người chơi lâu hơn.” Trong sáu phiên quan sát, hai người dừng ở cửa vì không hiểu mục tiêu, một người để game mở khi nghe điện thoại, ba người hoàn thành màn. Hãy viết một câu hỏi cho vòng tiếp, một thay đổi nhỏ, một chỉ số chính và một điều không được kết luận chỉ từ thời gian mở game.

### Bài 2. Tính đúng kết quả và mẫu số

Sáu người mới có kết quả: ba người thắng không trợ giúp ở giây 40, 60, 80; một người thắng có trợ giúp ở giây 100; hai người chưa thắng khi dừng ở giây 120. Tính tỷ lệ hoàn thành, tỷ lệ hoàn thành độc lập và trung vị thời gian của phiên thắng. Nêu vì sao không đưa hai mốc 120 vào thời gian hoàn thành.

### Bài 3. Chọn quyết định khi bằng chứng mâu thuẫn

Bản C có 5/6 người thao tác đầu đúng và 5/6 thắng không trợ giúp. Tuy nhiên, một lần bắt đầu lại giữ nhầm trạng thái cửa mở; ba trong sáu người đề nghị thêm màn khó hơn. Gate kỹ thuật yêu cầu bắt đầu lại phải về cửa khóa. Hãy ghi quyết định hiện tại, việc ưu tiên và phạm vi kết luận về nhu cầu thêm màn.

### Bài 4. Đóng vòng khi dữ liệu gửi lại và bị thiếu

Game một màn “Tàu Giấy” thử bản D với **bốn người mới**, mỗi người một phiên đầu trên cùng thiết bị. Gate đặt trước: ít nhất **3/4** người chọn đúng đối tượng ở hành động đầu trước trợ giúp, ít nhất **3/4** thắng không trợ giúp, và các ca kỹ thuật bắt đầu lại, từ chối thao tác sai đều đạt. Cửa sổ quan sát là 120 giây. Các dòng sau là bản xuất từ log; cặp `event_id` và toàn bộ nội dung giống nhau nghĩa là cùng một bản ghi gửi lại, không phải phiên mới.

| event_id | Người / phiên | Đầu đúng trước trợ giúp | Kết thúc | Có trợ giúp | elapsed_s |
| --- | --- | --- | --- | --- | --- |
| E01 | D01 / S01 | 1 | won | 0 | 40 |
| E02 | D02 / S02 | 1 | won | 0 | 60 |
| E02 | D02 / S02 | 1 | won | 0 | 60 |
| E03 | D03 / S03 | 0 | won | 1 | 90 |
| E04 | D04 / S04 | chưa có | chưa có | chưa có | chưa có |

Biên bản kỹ thuật đã đạt nhưng thiết bị của D04 mất kết nối khi gửi log; ghi chú quan sát cũng chưa được bàn giao, nên chưa biết kết quả của S04. Nộp: (a) bảng phiên sau khử trùng; (b) số kết quả đã biết, còn thiếu và trung vị thắng của phần dữ liệu đủ; (c) quyết định theo đúng gate bốn người; (d) một việc tiếp theo và cách ngăn nhầm bản ghi gửi lại với người thử mới. Không tự gán D04 thắng hoặc thất bại, không tuyển người thay thế rồi âm thầm bỏ phiên cũ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Có thể hỏi “Người lần đầu có nhận ra mục tiêu mở cửa trước khi được giúp không?”. Thử thêm nhãn hoặc một tín hiệu cụ thể, giữ bố trí và luật. Chỉ số chính có thể là số người thực hiện hành động mục tiêu đầu tiên đúng trước trợ giúp trên số người mới được quan sát hợp lệ. Thời gian mở game không tự chứng minh mức thích thú; trường hợp nghe điện thoại còn không phản ánh hoạt động chơi.

**Bài 2.** Hoàn thành 4/6, khoảng 66,7%; hoàn thành độc lập 3/6 = 50%. Các phiên thắng có thời gian 40, 60, 80, 100; trung vị là `(60 + 80) / 2 = 70` giây, với n = 4. Hai phiên hết cửa sổ chưa có thời gian thắng; 120 là thời lượng quan sát. Cần báo hai phiên `time_limit` cùng tỷ lệ hoàn thành, không bỏ chúng khỏi báo cáo tổng.

**Bài 3.** Chưa chốt đạt toàn bộ gate và chưa mở rộng phạm vi. Ưu tiên sửa khởi động lại, tái hiện ca lỗi và chạy hồi quy đúng bản đã sửa. Kết quả hành vi của những phiên đầu vẫn có giá trị trong phạm vi bản C, nhưng lỗi trạng thái khiến điều kiện vòng sau có thể sai. Ba lời đề nghị thêm màn là tín hiệu cần xem bối cảnh, không phải bằng chứng đủ rằng mọi người đều cần tăng độ khó hoặc cơ chế đã phù hợp dài hạn.

**Bài 4.** Giữ một E02 vì hai bản sao có cùng mã và cùng nội dung; tập phiên vẫn gồm S01–S04, tương ứng bốn người đã bắt đầu. S01 và S02 đã biết có đầu đúng và thắng độc lập; S03 thắng có trợ giúp, đầu đúng trước trợ giúp bằng 0; S04 còn thiếu cả nhãn hành vi lẫn kết thúc. Bản ghi E04 không được biến thành một lượt thắng hoặc một `time_limit` chỉ vì đã qua thời hạn truyền log.

| Người / phiên | Bản ghi giữ | Đầu đúng | Thắng độc lập | Thời gian thắng đã biết |
| --- | --- | --- | --- | --- |
| D01 / S01 | E01 | 1 | 1 | 40 giây |
| D02 / S02 | Một E02 | 1 | 1 | 60 giây |
| D03 / S03 | E03 | 0 | 0 | 90 giây, có trợ giúp |
| D04 / S04 | E04, chưa đủ dữ liệu | Chưa biết | Chưa biết | Chưa biết |

Ba phiên có kết quả đều thắng, thời gian 40, 60, 90 nên trung vị thắng **đã biết** là 60 giây, n = 3. Đây không phải trung vị hoàn thành của cả nhóm bốn người. Số đầu đúng đã biết = 2, số thắng độc lập đã biết = 2; nếu S04 đủ cả hai điều kiện, hai gate hành vi mới có thể đạt 3/4. Vì S04 chưa rõ, hiện có khoảng 2–3 kết quả đạt trên bốn người cho mỗi gate, không thể chốt PASS hoặc kết luận chắc chắn FAIL. Có thể báo thêm 2/3 trong ba phiên đủ dữ liệu để mô tả phần đã biết, nhưng phải ghi đúng mẫu số và không thay gate 3/4 bằng 2/3.

Quyết định: **chưa đủ bằng chứng để đóng gate hành vi**, chưa mở rộng phạm vi; gate kỹ thuật đã đạt vẫn được báo riêng. Ưu tiên tìm log/ghi chú của đúng S04 và xác minh cùng bản D. Nếu không phục hồi được, ghi rõ phiên thiếu và thiết kế phép thử tiếp với quy tắc xử lý thiếu dữ liệu đã chốt trước, không giả vờ bộ bốn người ban đầu đã đầy đủ. Giữ mã người, mã phiên và mã sự kiện; khử bản sao E02 theo hợp đồng, lưu dấu vết khử trùng. Nếu cùng mã mà nội dung khác nhau phải điều tra xung đột, không tùy tiện chọn dòng đẹp hơn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mã chạy đúng” và “người chơi hiểu luật” là hai kết luận khác nhau?
2. Nếu người cũ chơi bản A rồi bản B, điều gì làm việc so sánh khả năng học lần đầu trở nên khó diễn giải?
3. Vì sao gate hành vi đạt chưa đủ nếu bản dựng có lỗi bắt đầu lại?
4. Khi nào nên báo kết quả “chưa đủ bằng chứng” thay vì cố chọn giữ hoặc bỏ tính năng?
5. Vì sao một gói thay đổi gồm chữ và biểu tượng đạt gate chưa chứng minh riêng biểu tượng có hiệu quả?

<details>
<summary>Gợi ý đối chiếu câu hỏi tự kiểm tra</summary>

1. Kiểm thử chức năng xác nhận phép chuyển trạng thái và điều kiện luật; hiểu luật cần quan sát cách người chơi diễn giải thông tin và chọn hành động. Hệ thống có thể đúng nhưng phản hồi mơ hồ.
2. Họ đã học bố trí và quan hệ đối tượng từ A. Kết quả B trộn ảnh hưởng thay đổi với kinh nghiệm, nên không coi là người mới độc lập; có thể dùng thiết kế khác nếu câu hỏi là học hoặc thích nghi.
3. Gate là tập điều kiện, không phải cuộc bỏ phiếu giữa các chỉ số. Lỗi khởi động lại phá trạng thái đầu và tính nhất quán của các phiên tiếp theo; cần sửa và kiểm tra lại điều kiện liên quan.
4. Khi log thiếu, thiết bị hoặc kịch bản không nhất quán, lỗi chặn gây nhiễu, hoặc quan sát chưa phân biệt được các nguyên nhân. Kết quả hữu ích phải nêu rõ điều thiếu và một phép thử tiếp có khả năng giải quyết nó.
5. Vì đơn vị thay đổi được thử là cả gói; tác động quan sát có thể đến từ chữ, biểu tượng, sự phối hợp của chúng hoặc khác biệt giữa nhóm thử. Chỉ kết luận trong phạm vi gói ở điều kiện đó; muốn tách tác dụng cần phép thử phù hợp khác, không đổi cách diễn giải sau khi đã thấy kết quả.

</details>

## Checklist nghiệm thu vòng cải tiến

- [ ] Câu hỏi chỉ rõ người chơi, hành vi và điều kiện cần kiểm chứng, không chỉ ghi “vui hơn”.
- [ ] Giả thuyết, gate chính và rào chắn đã được lưu trước khi xem kết quả.
- [ ] Mỗi phiên truy được mã bản dựng, thiết bị, cấu hình và trạng thái bắt đầu đã quy định.
- [ ] Smoke test và ca hồi quy khóa cửa, cấp kết quả một lần, bắt đầu lại đều có bằng chứng của đúng bản dựng.
- [ ] Kịch bản điều phối nhất quán; thời điểm trợ giúp được ghi để không tính nhầm hoàn thành độc lập.
- [ ] Mã người, mã phiên và mã sự kiện cho phép phân biệt chơi lại, gửi lại và người mới.
- [ ] Phiên thiếu, crash, dừng tự nguyện và hết cửa sổ được báo riêng, không âm thầm bỏ khỏi mẫu số.
- [ ] Mọi tỷ lệ nêu tử số/mẫu số; trung vị nêu rõ tập phiên thắng và đơn vị giây.
- [ ] Quan sát, cách giải thích và đề xuất thay đổi được tách; kết luận không vượt thiết bị, nhóm người hoặc gói đã thử.
- [ ] Quyết định ghi giữ/sửa/bỏ/thử tiếp, điều chưa biết, việc tiếp theo và điều kiện đóng việc.
- [ ] Dữ liệu thu thập đúng phạm vi đã thông báo; quyền xem và thời hạn giữ dữ liệu thô được xác định.

## Ghi nhớ

Vòng lặp tốt không đo bằng số lần sửa hoặc số lượng nhận xét. Nó đo bằng khả năng chuyển một điều chưa rõ thành bằng chứng, rồi thành quyết định có giới hạn và kiểm tra được. Giữ bản dựng, mẫu số, thời điểm trợ giúp và lý do quyết định giúp vòng sau tiến lên thay vì quay lại tranh luận cũ.

## Tài liệu tham khảo

- [Unity Learn — Playtesting](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/playtesting): tài liệu chính thức về tổ chức chơi thử, thu thập thông tin thiết kế và vòng xem xét, thiết kế lại; dùng để học sâu hơn về kịch bản phiên thử.
- [Godot Engine — The Profiler](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/the_profiler.html): đối chiếu công cụ đo chi phí xử lý và phạm vi đo khi một vấn đề quan sát được liên quan đến thời gian khung hình; không thay việc quan sát trải nghiệm người chơi.
- [Game Accessibility Guidelines — Ensure no essential information is conveyed by a fixed colour alone](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/): hướng dẫn phối hợp màu với chữ, hình dạng hoặc dấu hiệu khác; hỗ trợ thiết kế biến thể tín hiệu của case study, không phải chứng nhận tiếp cận của bản dựng.
