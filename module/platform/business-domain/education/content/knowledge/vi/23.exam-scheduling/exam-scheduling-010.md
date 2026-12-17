# Thay ca, đổi phòng và công bố lịch thi điều chỉnh

> **Trọng tâm bài học:** Phân tích thay ca, đổi phòng như một thay đổi có kiểm soát của lịch thi đã công bố, từ kiểm tra ảnh hưởng đến triển khai đúng phiên bản. **Nguyên tắc cốt lõi:** Chỉ công bố phương án khả thi, đúng thẩm quyền và giữ đúng danh tính lần thi; việc thông báo phải được theo dõi riêng để không bỏ sót người bị ảnh hưởng.

## Mục tiêu học tập

- Phân biệt điều chỉnh ca/phòng với thay đổi lần đăng ký học phần, lần thi và nghĩa vụ dự thi.
- Khoanh vùng người học, cán bộ, phòng và các sự kiện phụ thuộc bị ảnh hưởng bởi một yêu cầu.
- Kiểm chứng sức chứa khả dụng, khoảng giữ phòng, giãn cách thi và thời gian báo trước theo đúng chính sách.
- Thiết kế hồ sơ phê duyệt, kiểm soát phiên bản và tiêu chí chặn công bố khi dữ liệu nền thay đổi.
- Xử lý thông báo thất bại, bổ sung người dự thi và ngoại lệ sát giờ mà không sửa sai lịch sử học vụ.

## 1. Mục tiêu và phạm vi nghiệp vụ

Một lịch thi đã công bố là cam kết phối hợp giữa người học, đơn vị tổ chức thi, giảng viên, cán bộ coi thi và đơn vị quản lý phòng. Thay ca hoặc đổi phòng không chỉ là sửa ngày giờ hay mã phòng: thay đổi có thể làm phát sinh trùng lịch, thiếu chỗ, sai danh sách dự thi, không đáp ứng hỗ trợ cá nhân hoặc đưa người học tới địa điểm cũ.

Bài này tập trung vào việc điều chỉnh **lịch thi đã được lập, đặc biệt lịch đã công bố**, từ tiếp nhận lý do, đánh giá ảnh hưởng, chọn phương án, phê duyệt đến công bố phiên bản mới và xử lý hậu quả. Việc thiết kế đề thi, chấm điểm và phúc khảo chỉ xuất hiện khi cần xác định ranh giới ảnh hưởng.

> Các quy định và số liệu trong ví dụ thuộc **cơ sở đào tạo giả định Học viện An Minh**. Chính sách giả định **AM-EXAM-2027.1** áp dụng cho kỳ học **HK2-2026-2027**, tại cơ sở Trung tâm. Đây là dữ liệu học tập, không phải quy chế chung cho mọi trường. Khi phân tích một cơ sở thực tế, phải xác định đúng phiên bản chính sách, kỳ học và phạm vi áp dụng.

## 2. Phân biệt đúng các đối tượng trước khi sửa lịch

| Đối tượng | Ý nghĩa trong bài toán điều chỉnh |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, chẳng hạn Cơ sở dữ liệu. Không tự mang một lịch thi duy nhất cho mọi kỳ. |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học. Nhiều lớp học phần có thể thi chung một sự kiện. |
| Kỳ học | Phạm vi thời gian học vụ. Chuyển giờ thi trong cùng kỳ không tự chuyển kết quả sang kỳ khác. |
| Lần đăng ký học phần | Gắn một người học với việc học học phần ở một đợt cụ thể. Người học lại có thể có lần đăng ký khác với lần trước. |
| Lần thi | Cơ hội dự thi cụ thể của người học đối với lần đăng ký hoặc quyết định học vụ liên quan. Phải phân biệt lần thi đã xếp lịch, hoãn, vắng và đã thực hiện. |
| Sự kiện thi | Đơn vị tổ chức có đề/hình thức, tập đối tượng dự thi, thời lượng và yêu cầu nguồn lực. Có thể bao gồm nhiều lớp học phần. |
| Ca thi | Khoảng thời gian được phép tổ chức thi. Cần giờ bắt đầu, giờ kết thúc và quy tắc về thời gian có mặt, chuẩn bị, thu bài. |
| Phân bổ phòng | Gán phòng, sức chứa theo cấu hình thi và danh sách người học vào sự kiện hoặc ca thi. Một sự kiện có thể dùng nhiều phòng. |
| Phiên bản lịch thi | Một bản lịch có mã phiên bản, trạng thái và thời điểm hiệu lực; ghi nhận cách tổ chức sự kiện tại thời điểm đó. |
| Yêu cầu điều chỉnh | Hồ sơ đề nghị thay đổi, gồm lý do, phạm vi, lịch gốc, phương án và quyết định. Không đồng nghĩa với lịch mới có hiệu lực. |

Ví dụ, sinh viên Lan học lại Cơ sở dữ liệu trong lớp `CSDL-02`. Việc chuyển lần thi cuối kỳ của lần đăng ký hiện tại sang phòng khác:

- Không tạo thêm lần đăng ký học phần.
- Không tự tăng số lần thi.
- Không sửa điểm hoặc lịch sử lần học trước.
- Không tự thay chương trình đào tạo đang áp dụng cho khóa của Lan.

Nếu người học đã dự thi nhưng được cho thi bổ sung theo một quyết định học vụ, đây không còn là việc “đổi phòng” của cùng một buổi thi. Cần xác định quyết định đó tạo lần thi mới, thay thế kết quả cũ hay xử lý theo cơ chế khác của chính sách áp dụng.

## 3. Phân loại thay đổi và mức ảnh hưởng

### 3.1. Không gộp mọi thay đổi vào một thao tác

| Loại thay đổi | Dữ liệu thay đổi | Kiểm tra trọng tâm |
|---|---|---|
| Đổi phòng, giữ nguyên ca | Tòa nhà, phòng, sơ đồ chỗ ngồi | Sức chứa, thiết bị, khả năng tiếp cận, thời gian di chuyển, coi thi |
| Thay ca, giữ phòng | Ngày, giờ bắt đầu/kết thúc | Trùng lịch người học, cán bộ, phòng; thời hạn; giãn cách thi |
| Đổi cả ca và phòng | Cả thời gian và địa điểm | Toàn bộ ràng buộc của hai loại trên |
| Chia một nhóm thi thành nhiều phòng cùng thời điểm | Phân bổ người học, cán bộ và tài liệu | Không bỏ sót hoặc phân bổ hai lần; đủ nguồn lực; yêu cầu bảo mật |
| Chuyển một phần người học sang thời điểm khác | Tập người dự thi và ca | Chính sách thi khác ca, công bằng, đề thi, bảo mật và danh tính lần thi |
| Hoãn hoặc hủy lịch đã công bố | Trạng thái tổ chức | Phân biệt “chưa có lịch thay thế” với “đã hủy quyền dự thi”; cơ chế công bố lại |

Đổi phòng sang một cơ sở xa có thể ảnh hưởng lớn hơn chuyển ca trong cùng tòa nhà. Không chỉ dựa vào tên loại thay đổi để quyết định mức phê duyệt.

### 3.2. Xác định phạm vi bằng danh sách thực tế

Phải xem tập người học **được dự kiến dự thi trong sự kiện**, không chỉ mã lớp học phần:

- Hai lớp học phần có thể dùng chung một lịch thi.
- Người học lại có thể được ghép vào một nhóm thi riêng.
- Người học có quyết định hoãn thi có thể không nằm trong lớp giảng dạy của kỳ hiện tại.
- Người được công nhận tín chỉ có thể không phải dự thi học phần này; phải dựa trên quyết định đã có hiệu lực, không suy đoán từ tên học phần tương đương.
- Một điều chỉnh có thể ảnh hưởng cả người học không thuộc sự kiện đang sửa, nếu họ dùng chung phòng hoặc cán bộ coi thi.

Việc kiểm tra tiên quyết thuộc chương trình áp dụng cho khóa và chính sách đăng ký tương ứng. Đổi lịch thi không phải lý do để tính lại toàn bộ điều kiện đăng ký theo một chương trình mới rồi tự loại người học. Nếu phát hiện hồ sơ không nhất quán, chuyển sang xử lý điều kiện dự thi có thẩm quyền và ghi nhận ảnh hưởng, thay vì lặng lẽ sửa danh sách.

## 4. Hồ sơ điều chỉnh và dấu vết cần giữ

Một hồ sơ có thể biểu diễn bằng các nhóm thông tin sau:

| Nhóm | Nội dung tối thiểu |
|---|---|
| Nhận diện | Mã yêu cầu, mã sự kiện thi, kỳ học, đơn vị tổ chức, cơ sở đào tạo |
| Căn cứ | Lý do, người đề nghị, thời điểm ghi nhận, bằng chứng cần thiết |
| Bản gốc | Mã phiên bản lịch đang hiệu lực, ca cũ, phòng cũ, danh sách dự thi tham chiếu |
| Phương án | Ca/phòng mới, phân bổ người học, nguồn lực thay thế, khoảng thời gian cần giữ |
| Chính sách | Mã và phiên bản chính sách; điều khoản cho từng ràng buộc và thẩm quyền |
| Ảnh hưởng | Người học, cán bộ, lịch khác bị ảnh hưởng; các xung đột và cách giải quyết |
| Quyết định | Người duyệt, phạm vi được duyệt, thời điểm, ngoại lệ và điều kiện kèm theo |
| Công bố | Phiên bản mới, thời điểm hiệu lực, kênh công bố chính thức, trạng thái đồng bộ |
| Thông báo | Người nhận, thông điệp gắn phiên bản, lần gửi, kết quả và việc cần theo dõi |
| Thực hiện | Danh sách dùng tại điểm thi, xác nhận bàn giao, sự cố và cách khép lại |

Không xóa ca và phòng cũ khỏi lịch sử. Cần trả lời được: **ai đổi, đổi từ đâu sang đâu, dựa trên chính sách nào, ai duyệt và người học thấy bản nào tại thời điểm nào**.

Một yêu cầu điều chỉnh nhiều sự kiện phải liệt kê rõ từng sự kiện. Phê duyệt “đổi lịch Cơ sở dữ liệu” không đủ để suy ra quyền sửa mọi lớp, mọi kỳ có cùng tên học phần.

## 5. Ràng buộc phải kiểm tra

### 5.1. Chính sách áp dụng

Trước khi so sánh phương án, cần khóa ngữ cảnh quyết định:

1. Cơ sở đào tạo và cơ sở tổ chức thi.
2. Kỳ học, loại thi, hình thức thi.
3. Chương trình áp dụng cho khóa khi liên quan đến nghĩa vụ hoặc điều kiện dự thi.
4. Phiên bản quy chế học vụ và chính sách tổ chức thi đang áp dụng.
5. Thẩm quyền điều chỉnh thông thường và thẩm quyền ngoại lệ.

Ví dụ về các quy tắc có thể tồn tại nhưng **không được mặc định là quy định chung**:

- Thời gian báo trước tối thiểu.
- Số buổi thi tối đa trong một ngày hoặc khoảng cách giữa hai bài thi.
- Khoảng di chuyển tối thiểu giữa hai cơ sở.
- Thời gian khóa danh sách dự thi.
- Trường hợp được đổi lịch khẩn cấp.
- Cấp phê duyệt khi thay ngày so với chỉ đổi phòng.
- Cách xử lý người học đã đến địa điểm cũ.

Nếu có chính sách mới ban hành giữa kỳ, phải kiểm tra phạm vi và điều khoản chuyển tiếp. Không mặc định lấy bản mới nhất cho mọi lần thi.

### 5.2. Người học và thời gian

Kiểm tra theo từng người học, bao gồm người học lại hoặc thi hoãn được ghép vào sự kiện:

- Có bài thi khác trùng khoảng thời gian không?
- Có khoảng di chuyển hoặc thời gian nghỉ bắt buộc theo chính sách không?
- Có lịch thực hành, thực tập hoặc nghĩa vụ được chính sách bảo vệ không?
- Có hỗ trợ cá nhân đã được phê duyệt, chẳng hạn thêm thời gian hoặc phòng phù hợp không?
- Phương án có vượt thời hạn hoàn tất đánh giá của kỳ học không?

Hai khoảng thi không chồng nhau về giờ vẫn có thể không khả thi. Thi kết thúc lúc 10:00 ở cơ sở A và bắt đầu lúc 10:15 ở cơ sở B không mặc nhiên là hợp lệ.

Thời gian chiếm dụng phòng và thời gian dự thi cũng khác nhau. Phòng có thể cần được giữ trước để chuẩn bị và sau để thu bài. Với người được thêm thời gian, giờ kết thúc kiểm tra phải tính theo thời lượng thực tế đã được phê duyệt.

### 5.3. Phòng và sức chứa

Không dùng sức chứa giảng đường thông thường thay cho sức chứa theo cấu hình thi. Cần xác nhận:

- Số chỗ thi khả dụng, không tính máy hỏng hoặc chỗ bị khóa.
- Hình thức thi: máy tính, viết, vấn đáp, thực hành.
- Thiết bị, phần mềm hoặc vật tư cần thiết.
- Khả năng tiếp cận và điều kiện hỗ trợ cá nhân.
- Thời gian chuẩn bị, chuyển tiếp và bàn giao.
- Phòng có bị giữ bởi sự kiện khác, bảo trì hoặc kiểm định không.

Đủ chỗ không có nghĩa là đúng phòng. Một phòng 100 chỗ nhưng không có máy tính không đáp ứng bài thi yêu cầu mỗi người một máy.

### 5.4. Cán bộ và tài liệu tổ chức

Điều chỉnh cần kiểm tra lại cán bộ coi thi, giám sát, hỗ trợ kỹ thuật, bàn giao phòng và vận chuyển tài liệu theo chính sách của cơ sở.

Nếu đổi một phần người học sang ca khác, cần đánh giá hình thức đề thi và bảo mật. Không suy ra rằng tách ca luôn được phép chỉ vì cả hai ca đều còn phòng.

## 6. Quy trình từ đề nghị đến lịch mới có hiệu lực

### Bước 1: Tiếp nhận và xác định tình trạng hiện tại

Ghi nhận lý do như phòng hỏng, mất điện dự kiến, sự kiện bắt buộc hoặc xung đột đã được xác minh. Xác định:

- Lịch đang ở bản nháp hay đã công bố?
- Người học đã được thông báo chưa?
- Đã phát hành danh sách phòng, sơ đồ chỗ ngồi hoặc phân công coi thi chưa?
- Buổi thi đã bắt đầu, đã có người hoàn thành hay chưa?

Nếu đã có người thực hiện bài thi, không sửa lịch quá khứ để làm như mọi người chưa thi. Cần hồ sơ sự cố và quyết định học vụ thích hợp cho phần bị ảnh hưởng.

### Bước 2: Khoanh vùng tác động

Chốt bản lịch làm căn cứ và trích tập người học dự kiến bị ảnh hưởng tại thời điểm đánh giá. Xác định các lịch liên quan qua người học, phòng và cán bộ.

Cần ghi cả ảnh hưởng dây chuyền. Chuyển sự kiện A vào phòng đang có B không thể chỉ ghi “A không trùng lịch người học”; còn phải có phương án hợp lệ cho B.

### Bước 3: Tạo và so sánh phương án

Ưu tiên phương án ít gây xáo trộn khi các điều kiện khác tương đương, nhưng không hy sinh ràng buộc bắt buộc. Ví dụ:

- Đổi sang phòng tương đương cùng tòa nhà, giữ ca.
- Phân bổ sang hai phòng cùng ca nếu chính sách và nguồn lực cho phép.
- Chuyển ca nhưng giữ địa điểm.
- Hoãn để có phương án an toàn thay vì công bố một ca chưa được kiểm chứng.

Phân biệt **ràng buộc bắt buộc** và **tiêu chí tối ưu**. Không dùng điểm “ít người bị ảnh hưởng” để bù cho một phòng thiếu chỗ hoặc một người học bị trùng thi.

### Bước 4: Giữ nguồn lực và thẩm định

Phương án được chọn cần có xác nhận nguồn lực. Trạng thái “đang đề nghị dùng phòng” khác với “phòng đã được giữ”.

Một lượt kiểm tra thành công không đảm bảo phương án vẫn còn hợp lệ sau vài giờ. Cần quy định thời hạn giữ phòng và điều kiện kiểm tra lại khi danh sách, lịch khác hoặc nguồn lực thay đổi.

### Bước 5: Phê duyệt đúng phạm vi

Người duyệt cần thấy:

- Bản gốc và bản đề xuất.
- Các đối tượng bị ảnh hưởng.
- Kết quả kiểm tra ràng buộc.
- Những ngoại lệ, căn cứ và người có quyền quyết định ngoại lệ.
- Kế hoạch công bố và xử lý người chưa nhận được thông tin.

Người duyệt cho phép đổi phòng không đồng nghĩa đã cho phép đổi ngày. Thay đổi nội dung trọng yếu sau phê duyệt phải được duyệt lại theo chính sách.

### Bước 6: Kiểm tra cuối và công bố

Ngay trước công bố, đối chiếu lại với trạng thái hiện tại:

- Bản lịch gốc có còn là bản hiệu lực không?
- Phòng và cán bộ còn sẵn sàng không?
- Danh sách dự thi có thay đổi không?
- Có người học mới phát sinh trùng lịch không?
- Phê duyệt có còn đúng với nội dung sắp công bố không?

Chỉ đưa bản mới vào sử dụng khi các điều kiện đạt hoặc có ngoại lệ hợp lệ. Bản cũ được đánh dấu **đã bị thay thế**, không bị xóa.

### Bước 7: Thông báo, đồng bộ và theo dõi

Cập nhật kênh lịch chính thức, danh sách tại phòng, tài liệu coi thi và các kênh đã công bố trước đó. Theo dõi các trường hợp gửi thất bại hoặc chưa xác nhận khi chính sách yêu cầu.

### Bước 8: Xác nhận tổ chức và khép lại

Trước buổi thi, xác nhận đơn vị tổ chức dùng đúng phiên bản. Sau khi sự kiện được tổ chức hoặc chuyển sang xử lý sự cố, khép hồ sơ điều chỉnh với kết quả thực tế. Không coi “đã gửi email” là dấu hiệu đủ để khép mọi việc.

## 7. Trạng thái lịch, yêu cầu và thông báo phải tách biệt

Một mô hình trạng thái nghiệp vụ có thể gồm:

```mermaid
flowchart TD
    subgraph R["Yêu cầu điều chỉnh"]
        R1["Đề nghị"] --> R2["Đang đánh giá"]
        R2 --> R3["Chờ duyệt"]
        R2 --> RX["Rút yêu cầu hoặc hết hiệu lực phương án"]
        R3 --> R4["Đã duyệt"]
        R3 --> RN["Từ chối"]
        R4 --> R5["Đã triển khai"]
    end
    subgraph V["Phiên bản lịch"]
        V1["Nháp"] --> V2["Đã kiểm tra"]
        V2 --> V3["Đã duyệt"]
        V3 --> V4["Đã công bố, có hiệu lực"]
        V4 --> V5["Đã bị thay thế bởi bản kế tiếp"]
    end
    subgraph N["Thông báo cho từng người nhận"]
        N1["Chờ gửi"] --> N2["Đã gửi"]
        N2 --> N3["Đã giao nếu kênh xác nhận được"]
        N2 --> N4["Thất bại"]
        N4 --> N5["Gửi lại hoặc chuyển kênh"]
        N5 --> N2
        N3 --> N6["Theo dõi xác nhận đã biết nếu chính sách yêu cầu"]
    end
    R4 -. "Phạm vi phê duyệt phải khớp" .-> V3
    V4 -. "Triển khai bản hiệu lực" .-> R5
    V4 -. "Phát sinh công việc thông báo" .-> N1
```

Các trạng thái này không thay thế nhau:

- Yêu cầu được duyệt nhưng lịch mới chưa công bố: người học vẫn cần một lịch chính thức rõ ràng.
- Lịch mới đã hiệu lực nhưng email thất bại: đây là vấn đề thông báo cần xử lý, không tự động phục hồi lịch cũ.
- Email đã giao không chứng minh người học đã đọc.
- Một người xác nhận đã biết không làm lịch có hiệu lực sớm hơn quy định.

Nếu cơ sở cho phép công bố trước một bản sẽ có hiệu lực trong tương lai, giao diện phải hiển thị rõ thời điểm bắt đầu hiệu lực. Trong mỗi phạm vi sự kiện và thời điểm áp dụng, không để có hai bản cùng được hiểu là lịch đang hiệu lực.

## 8. Thay đổi đồng thời và tính nhất quán nghiệp vụ

### 8.1. Hai người cùng đổi một lịch

Cán bộ A đề xuất đổi sang phòng P2 dựa trên phiên bản V3. Cán bộ B đổi sang phòng P3 và công bố V4 trước.

Đề xuất của A không còn được công bố trực tiếp dựa trên V3. Cần đối chiếu V4, đánh giá lại phần bị ảnh hưởng và duyệt lại nếu nội dung thay đổi. Nếu không, lịch mới có thể vô tình ghi đè một quyết định vừa được công bố.

### 8.2. Hai sự kiện cùng tranh một phòng cuối

Hai sự kiện cùng thấy phòng máy còn trống không có nghĩa cả hai đều được giữ phòng đó. Việc xác nhận nguồn lực phải bảo đảm chỉ một sự kiện chiếm cùng phòng, cùng khoảng thời gian không tương thích.

Đây là tranh chấp **nguồn lực thi**, khác với tranh suất cuối khi đăng ký lớp học phần. Điều chỉnh phòng không được tự rút một người khỏi lớp đã đăng ký để làm đủ chỗ thi.

### 8.3. Người học được bổ sung sau đánh giá

Nếu có quyết định bổ sung một người vào danh sách dự thi:

1. Xác minh quyết định và lần thi liên quan.
2. Tính lại số chỗ, hỗ trợ cá nhân và xung đột của người đó.
3. Cập nhật phiên bản danh sách và các phân bổ liên quan.
4. Nếu vượt khả năng tổ chức, xử lý theo thẩm quyền, không tự cho người này thi đứng, mượn tài khoản hoặc dùng chỗ không đạt yêu cầu.

Nếu cơ sở dùng danh sách chờ xếp ca thi, phải định nghĩa rõ đó là chờ **phân ca/phòng**, không phải danh sách chờ đăng ký học phần. Khi giải phóng chỗ, việc đưa người học vào ca vẫn phải kiểm tra lại ràng buộc, không chỉ lấy người đầu hàng đợi.

### 8.4. Điều chỉnh theo nhóm không được công bố nửa vời

Nếu đổi A chỉ hợp lệ khi đổi cả B, hai thay đổi tạo thành một nhóm phụ thuộc. Không công bố A trước rồi để B ở trạng thái không còn phòng.

Về nghiệp vụ, hoặc cả nhóm chuyển sang phương án hợp lệ, hoặc lịch hiện hành được giữ và nhóm điều chỉnh vẫn chờ xử lý. Các kênh có thể cập nhật với độ trễ khác nhau, nhưng phải có một nguồn lịch chính thức và cách nhận diện bản cũ rõ ràng.

## 9. Sản phẩm mẫu: đổi phòng cho kỳ thi máy tính

### 9.1. Dữ kiện

Theo chính sách giả định **AM-EXAM-2027.1**:

- Thay đổi thông thường phải được công bố ít nhất 48 giờ trước giờ bắt đầu mới.
- Người học phải có ít nhất 30 phút giữa hai bài thi tại cùng cơ sở.
- Phòng được giữ từ 15 phút trước đến 15 phút sau buổi thi.
- Đổi phòng cùng ca do Trưởng bộ phận Khảo thí duyệt; đổi ngày hoặc ca cần Trưởng phòng Đào tạo duyệt.
- Ngoại lệ khẩn cấp phải có quyết định riêng, không được bỏ qua kiểm tra an toàn và sức chứa.

Sự kiện `EX-CSDL-271` gộp lớp `CSDL-01` và `CSDL-02`, thuộc HK2-2026-2027:

| Thuộc tính | Giá trị |
|---|---|
| Phiên bản lịch hiện hành | V3 |
| Ca hiện hành | 08:00–09:30 ngày 20/05/2027 |
| Phòng | LAB-A, 60 máy khả dụng khi lập lịch |
| Danh sách dự thi hiện hành | 58 người, gồm 6 người học lại trong tổng số 58 |
| Tình trạng lần thi | Chưa ai bắt đầu thi; đây là buổi thi cho các lần thi đã được xác định |
| Sự cố phát hiện | 10:00 ngày 16/05/2027, LAB-A chỉ còn 50 máy sử dụng được |
| Múi giờ | Asia/Ho_Chi_Minh |

Danh sách 58 người đã bao gồm toàn bộ người được dự thi trong ví dụ; không có người cần thêm thời gian hoặc yêu cầu hỗ trợ riêng. Người học thuộc các khóa khác nhau được xác nhận dự thi theo đúng chương trình và chính sách của từng khóa. Không tính 6 người học lại thêm lần nữa.

Nguồn lực và xung đột đã xác minh:

- LAB-B có 60 máy khả dụng, cùng cơ sở, phù hợp hình thức thi và trống trong 07:45–09:45 ngày 20/05.
- LAB-B trống cả buổi chiều; đủ cán bộ cho phương án chiều.
- Phòng H201 có 80 chỗ ngồi nhưng không có máy tính.
- Nếu chuyển sang 13:00–14:30 ngày 20/05, hai người trong danh sách có bài thi khác lúc 14:00–15:30.
- Phương án giữ buổi sáng tại LAB-B không tạo xung đột người học, cán bộ hoặc nguồn lực khác.
- Cán bộ coi thi của ca sáng đã xác nhận có thể chuyển sang LAB-B.

### 9.2. Đánh giá phương án

| Phương án | Kết quả | Giải thích |
|---|---|---|
| Giữ LAB-A với 58 người | Không đạt | Thiếu 8 máy; không lấy sức chứa cũ làm căn cứ |
| Đổi sang H201, giữ ca | Không đạt | Đủ ghế nhưng không đáp ứng hình thức thi trên máy |
| Đổi sang LAB-B, giữ ca | Đạt với dữ kiện đã xác minh | Đủ 60 máy cho 58 người, giữ được khoảng chuẩn bị/thu bài, không phát sinh xung đột |
| Chuyển sang 13:00–14:30 | Không đạt | Hai người bị chồng thời gian với bài thi lúc 14:00 |
| Loại hai người khỏi danh sách để dùng ca chiều | Không phải phương án hợp lệ | Không có căn cứ học vụ để tước quyền dự thi nhằm thuận tiện xếp lịch |

Nếu V4 được công bố lúc 15:00 ngày 16/05/2027, thời gian báo trước đến 08:00 ngày 20/05 là **89 giờ**, đạt ngưỡng giả định 48 giờ. Khoảng giữ LAB-B là **07:45–09:45**, tổng cộng **120 phút**. Hai máy còn dư không phải hai suất đăng ký học phần mới.

### 9.3. Kết quả điều chỉnh cần đạt

- V4 thay V3: chỉ phòng đổi từ LAB-A sang LAB-B, ca vẫn là 08:00–09:30 ngày 20/05.
- 58 người vẫn gắn đúng các lần thi đã xác định; không phát sinh lần thi mới vì đổi phòng.
- Danh sách phòng và tài liệu coi thi ghi V4 hoặc mã phát hành tương ứng, không còn dùng bản chỉ LAB-A.
- LAB-B được giữ; việc giải phóng LAB-A và ghi nhận tình trạng hỏng được điều phối với đơn vị phòng.
- Người duyệt đúng thẩm quyền đổi phòng cùng ca.
- Hồ sơ giữ nguyên lý do, V3, V4, kết quả kiểm tra và lịch sử thông báo.

Nếu sau phê duyệt có một người được bổ sung, tổng thành 59 và vẫn dưới 60 máy. Tuy nhiên, vẫn phải kiểm tra lịch cá nhân của người mới; “còn một máy” chưa chứng minh phương án hợp lệ.

### 9.4. Hồ sơ đầu ra và tiêu chí nghiệm thu hoàn chỉnh

Hồ sơ mẫu dưới đây cụ thể hóa phương án LAB-B. Đây là thiết kế kết quả cần lưu, không phải khẳng định quyết định thực tế đã được ban hành. Bản công bố chỉ được phát hành sau khi mọi điều kiện trong hồ sơ được xác nhận.

| Thành phần hồ sơ | Giá trị hoặc điều kiện phải lưu |
|---|---|
| Phạm vi | Học viện An Minh, cơ sở Trung tâm, HK2-2026-2027; sự kiện EX-CSDL-271; CSDL-01 và CSDL-02 |
| Căn cứ | LAB-A chỉ còn 50 máy tại 10:00 ngày 16/05/2027; chính sách AM-EXAM-2027.1 |
| Bản đối chiếu | V3 đang hiệu lực; danh sách dự thi đúng 58 người, gồm 6 người học lại; lưu tham chiếu phiên bản danh sách dùng để kiểm tra |
| Nội dung được duyệt | Chỉ chuyển LAB-A sang LAB-B; giữ 08:00–09:30 ngày 20/05/2027, Asia/Ho_Chi_Minh; giữ nguyên liên kết tới lần đăng ký và lần thi |
| Nguồn lực | LAB-B có 60 máy khả dụng, giữ 07:45–09:45; cán bộ ca sáng xác nhận; không có xung đột và không có hỗ trợ riêng trong danh sách này |
| Thẩm quyền | Trưởng bộ phận Khảo thí duyệt đổi phòng cùng ca; hồ sơ có người duyệt, thời điểm và nội dung phê duyệt thực tế |
| Cửa kiểm tra cuối | V3 còn là bản gốc hợp lệ, danh sách và nguồn lực chưa đổi; nội dung sắp công bố khớp nội dung đã duyệt; nếu không đạt thì dừng phát hành |
| Phát hành dự kiến | V4 công bố và có hiệu lực lúc 15:00 ngày 16/05/2027; báo trước 89 giờ; V3 được đánh dấu đã bị thay thế, giữ lịch sử |
| Triển khai | Cổng lịch chính thức, phân phòng cá nhân, danh sách phòng và tài liệu coi thi dùng V4; thông báo như mục 10.1, không lộ dữ liệu hỗ trợ cá nhân |
| Theo dõi và khép hồ sơ | Lưu kết quả gửi theo người nhận; xử lý lỗi gửi; xác nhận điểm thi dùng V4 trước buổi thi và ghi kết quả tổ chức thực tế |

Các tiêu chí Given–When–Then cho chính hồ sơ này:

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả phải kiểm chứng |
|---|---|---|---|
| AC1 | V3 còn hiệu lực, 58 người, LAB-B và cán bộ còn được xác nhận, phê duyệt đúng phạm vi | Công bố lúc 15:00 ngày 16/05 | V4 có hiệu lực với LAB-B và ca cũ; V3 bị thay thế; các lần thi không bị nhân bản |
| AC2 | Hồ sơ đã kiểm tra trên V3 nhưng một bản mới đã có hiệu lực trước lúc phát hành | Yêu cầu công bố phương án cũ | Chặn công bố trực tiếp; đối chiếu bản hiện hành, kiểm tra lại ảnh hưởng và duyệt lại nếu nội dung thay đổi |
| AC3 | Một người được bổ sung hợp lệ sau duyệt, đưa tổng từ 58 lên 59 | Kiểm tra cuối trước công bố | Tính lại lịch cá nhân, hỗ trợ và phân phòng; 59 nhỏ hơn 60 chỉ đạt sức chứa, chưa tự đạt toàn bộ điều kiện |
| AC4 | V4 đã hiệu lực, một số thông báo bị lỗi | Nhận kết quả gửi thất bại | Tạo việc gửi lại/chuyển kênh theo chính sách; không khôi phục V3 cho riêng người chưa nhận và không tự ghi vắng thi |

**Ba lựa chọn thiết kế quan trọng:**

1. **Gắn bản lịch với phiên bản danh sách:** sức chứa 60 chỉ có ý nghĩa đối với đúng tập người đã kiểm tra. Khi danh sách thay đổi, bằng chứng kiểm tra cũ không đủ để phát hành mà không đối chiếu lại.
2. **Lưu cả khoảng thi và khoảng giữ phòng:** ca 90 phút chiếm phòng 120 phút theo chính sách này. Chỉ lưu giờ thi sẽ bỏ qua va chạm khi chuẩn bị hoặc thu bài.
3. **Tách hiệu lực lịch khỏi kết quả thông báo:** một bản lịch thống nhất giúp tổ chức thi nhất quán; hàng công việc thông báo riêng bảo đảm người gửi lỗi vẫn được theo dõi, thay vì tạo nhiều lịch hiệu lực khác nhau.

## 10. Công bố lịch điều chỉnh để không gây hiểu nhầm

### 10.1. Thông điệp tối thiểu

Thông báo nên thể hiện phần thay đổi trước, rồi nhắc lại lịch có hiệu lực:

> **Điều chỉnh phòng thi Cơ sở dữ liệu – EX-CSDL-271, HK2-2026-2027**  
> Phòng thi đổi từ **LAB-A** sang **LAB-B**, cơ sở Trung tâm.  
> **Giờ thi không đổi: 08:00–09:30 ngày 20/05/2027, múi giờ Asia/Ho_Chi_Minh.**  
> Áp dụng cho danh sách dự thi của CSDL-01 và CSDL-02 thuộc sự kiện EX-CSDL-271.  
> Lịch chính thức hiện hành: **V4**, có hiệu lực từ 15:00 ngày 16/05/2027; thay thế V3.  
> Xem phân phòng cá nhân tại cổng lịch thi chính thức. Nếu thông tin cá nhân không khớp, liên hệ bộ phận Khảo thí theo đầu mối trên cổng.

Đây là mẫu nội dung học tập, không phải thông báo đã được gửi.

Không chỉ viết “lịch mới như file đính kèm”, vì người học có thể chỉ nhìn bản xem trước hoặc giữ tệp cũ. Không viết “giữ nguyên các thông tin khác” khi thực tế có thay đổi sơ đồ chỗ ngồi hoặc giờ có mặt.

### 10.2. Nguồn chính thức và các bản sao

Cơ sở cần chỉ định nơi có giá trị tra cứu lịch hiện hành. Email, tin nhắn và tệp xuất nên:

- Gắn mã sự kiện và phiên bản.
- Dẫn người học tới lịch cá nhân hiện hành.
- Tránh tạo nhiều tệp đều tên “lịch cuối cùng”.
- Hiển thị rõ bản đã bị thay thế khi người học mở liên kết cũ.
- Cập nhật bảng tại địa điểm cũ nếu vẫn có nguy cơ người học đến nhầm.

Không công khai toàn bộ danh sách và thông tin hỗ trợ cá nhân để báo đổi phòng. Thông tin cá nhân phải được phân phối đúng đối tượng, còn thông báo chung chỉ cần đủ để nhận diện phạm vi.

### 10.3. Đo mức độ tiếp cận đúng

Theo dõi riêng:

- Số người thuộc phạm vi cần nhận.
- Số thông báo đã gửi, đã giao nếu kênh có dữ liệu.
- Số lỗi cần xử lý.
- Số người đã xác nhận biết khi chính sách yêu cầu.
- Cán bộ và điểm thi đã xác nhận dùng đúng bản.

Mẫu số phải là tập người nhận của phiên bản liên quan. Không lấy số email gửi thành công chia cho sĩ số lớp cũ khi danh sách dự thi đã thay đổi.

## 11. Tình huống ngoại lệ và phục hồi

| Tình huống | Cách phân tích và xử lý |
|---|---|
| Phòng mới mất khả dụng sau phê duyệt, trước công bố | Dừng công bố phương án đó; chọn phương án khác, kiểm tra và phê duyệt lại theo mức thay đổi |
| Lịch V4 đã hiệu lực nhưng thông báo cho một số người thất bại | Giữ nguồn lịch rõ ràng; gửi lại hoặc chuyển kênh theo chính sách, theo dõi riêng nhóm chưa tiếp cận |
| Một cổng phụ vẫn hiển thị V3 | Ghi nhận lỗi đồng bộ, cảnh báo bản cũ và sửa nguồn phụ; không để hai kênh cùng tự nhận là lịch mới nhất |
| Muốn quay về phòng cũ sau khi đã công bố V4 | Tạo thay đổi tiếp theo, chẳng hạn V5, sau khi kiểm tra và duyệt; không xóa V4 để làm như chưa từng công bố |
| Sự cố sát giờ thi, không đạt thời gian báo trước | Kích hoạt cơ chế khẩn cấp của đúng chính sách; người có thẩm quyền quyết định, bố trí hướng dẫn tại điểm cũ và ghi lại cách hỗ trợ |
| Một số người đã bắt đầu hoặc hoàn thành bài | Tách quản lý sự cố thi khỏi việc sửa lịch; không đổi giờ quá khứ hoặc tự tạo lần thi mới cho tất cả |
| Người học đến phòng cũ do thông báo không tiếp cận được | Ghi nhận chứng cứ và chuyển xử lý theo chính sách; không tự quy kết vắng thi chỉ từ dữ liệu quẹt thẻ ở phòng mới |
| Đổi lịch làm chậm chốt điểm hoặc xét tốt nghiệp | Báo ảnh hưởng tới mốc liên quan và người có thẩm quyền; không tự sửa điểm hoặc đẩy hồ sơ sang đợt tốt nghiệp khác |
| Người học đang chờ phúc khảo một lần thi trước | Giữ tách hồ sơ phúc khảo và lần thi đang xếp; chỉ thay đổi nghĩa vụ dự thi khi có quyết định học vụ có hiệu lực |

Một phương án “quay lại như cũ” vẫn là quyết định mới nếu người học đã nhận thông báo thay đổi. Cần thông báo rõ, không coi đó là thao tác hoàn tác vô hình.

## 12. Tiêu chí kiểm chứng nghiệp vụ

Các tiêu chí sau phải được cụ thể hóa theo chính sách và dữ liệu của cơ sở, không thay thế cho quy chế:

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Đổi phòng giữ ca, đủ điều kiện và đúng thẩm quyền | Công bố được bản mới; giữ nguyên liên kết lần đăng ký và lần thi |
| Phòng có đủ ghế nhưng thiếu máy theo hình thức thi | Không được coi là đạt sức chứa phù hợp |
| Hai bài không chồng giờ nhưng thiếu khoảng cách bắt buộc | Phương án không đạt hoặc phải qua ngoại lệ được phép |
| Hai yêu cầu cùng giữ một phòng trong khoảng trùng nhau | Không cho cả hai trở thành phương án được xác nhận nguồn lực |
| Yêu cầu dựa trên V3 nhưng V4 đã có hiệu lực | Không ghi đè; bắt buộc đối chiếu và kiểm tra lại |
| Người học được bổ sung sau khi phương án đã kiểm tra | Kiểm tra lại danh sách, sức chứa và lịch cá nhân trước công bố |
| Một nhóm đổi lịch có phụ thuộc qua phòng | Không công bố phần làm phần còn lại mất điều kiện tổ chức |
| Phương án được duyệt phòng B nhưng bản sắp công bố là phòng C | Chặn triển khai ngoài phạm vi phê duyệt |
| Thông báo thất bại sau khi lịch mới hiệu lực | Có công việc xử lý thông báo, không âm thầm chuyển người đó về lịch cũ |
| Người học mở bản xuất cũ | Có dấu hiệu nhận biết bản đã bị thay thế và cách tra lịch hiện hành |
| Yêu cầu đổi phòng cho một lần thi đã hoàn thành | Không sửa lịch sử để thay kết quả tổ chức; chuyển quy trình sự cố phù hợp |
| Chuyển một nhóm người sang ca khác | Đánh giá riêng thẩm quyền, bảo mật, công bằng và nhận diện lần thi |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy sức chứa 60 máy trong hồ sơ phòng dù 10 máy đã hỏng | Không xác minh cấu hình thi hiện tại; 58 người tới nhưng chỉ có 50 chỗ phù hợp | Dùng số máy khả dụng tại thời điểm xác nhận. Sai: 58 ≤ 60 nên đạt → Đúng: 58 > 50 nên không đạt, tìm phòng khác |
| Chỉ kiểm tra hai bài không chồng giờ | Bỏ qua giãn cách hoặc di chuyển; người học không thể đến bài kế tiếp hợp lệ | Tính cả khoảng nghỉ theo chính sách. Sai: kết thúc 08:45, bắt đầu 09:00 là được → Đúng: 15 phút < 30 phút của AM-EXAM-2027.1 nên không đạt thông thường |
| Công bố đề xuất trên V3 sau khi V4 đã hiệu lực | Không kiểm soát bản gốc; có thể ghi đè đổi phòng hoặc danh sách vừa được duyệt | Chặn phát hành trên bản lỗi thời; đối chiếu V4, kiểm tra lại và duyệt lại phần thay đổi, không chỉ đổi nhãn V3 thành V4 |
| Dùng chức năng đổi phòng để sinh lần thi mới hoặc xóa người học lại | Nhầm đối tượng tổ chức với quyền dự thi; làm sai số lần thi và lịch sử học vụ | Giữ liên kết tới lần đăng ký/lần thi đã xác định; nếu thay nghĩa vụ thi phải có quyết định riêng theo chương trình và chính sách áp dụng |
| Coi phòng đang hiển thị trống là phòng đã được giữ | Hai sự kiện có thể cùng tranh phòng cuối và cùng được duyệt | Xác nhận giữ phòng trên toàn khoảng chuẩn bị–thi–thu bài; chỉ một phương án không tương thích được xác nhận, phương án thua phải tìm nguồn lực khác |
| Xem “đã gửi email” là đủ để đóng hồ sơ | Trộn trạng thái thông báo với hiệu lực lịch; người học đến phòng cũ trong khi cán bộ dùng bản mới | Theo dõi gửi, giao, lỗi và xác nhận riêng; gửi lại/chuyển kênh đúng chính sách, xác nhận tài liệu điểm thi dùng bản hiệu lực trước khi khép hồ sơ |
| Công khai cả danh sách kèm hỗ trợ cá nhân trong thông báo đổi phòng | Dùng tệp nội bộ làm thông báo chung; tiết lộ dữ liệu không cần thiết | Thông báo chung chỉ nêu phạm vi và thay đổi; cung cấp phân phòng/hỗ trợ qua kênh cá nhân được phân quyền, không đính kèm danh sách hỗ trợ toàn bộ |

## Bài thực hành

Bốn bài độc lập, không cộng gộp số người giữa các bài. Tất cả dùng Học viện An Minh, cơ sở Trung tâm, HK2-2026-2027 và chính sách giả định AM-EXAM-2027.1 ở mục 9; các giờ đều thuộc Asia/Ho_Chi_Minh. Chỉ sử dụng dữ kiện của từng bài, không tự giả định đã có phê duyệt hoặc quyết định mới.

### Bài 1. Đổi phòng cùng ca và tính khoảng giữ

Sự kiện EX-01 có 40 người, đã gồm 4 người học lại, chưa ai bắt đầu thi. Ca thi 10:00–11:30 ngày 20/05/2027 tại R1. R1 mất khả dụng; R2 có 42 máy hoạt động, đúng hình thức thi, trống 09:45–11:45 cùng ngày. Không có hỗ trợ riêng hoặc xung đột người học/cán bộ; cán bộ xác nhận chuyển phòng. Bản lịch hiện hành và danh sách không đổi. Dự kiến công bố lúc 10:00 ngày 17/05/2027.

**Đầu ra:** Lập một dòng phương án gồm số người, sức chứa dư, khoảng giữ phòng, số giờ báo trước, cấp duyệt và kết luận đủ điều kiện nào; nêu những xác nhận cần có trước khi phát hành. Giải thích có sinh thêm lần thi cho 4 người học lại hay không.

### Bài 2. Đề xuất hợp lệ trên phiên bản đã cũ

Yêu cầu DC-02 dựa trên V3 của EX-02, đổi sang P2 và đã được duyệt chỉ cho nội dung đó. Trong lúc chờ công bố, V4 của cùng sự kiện đã có hiệu lực, dùng P3 và có danh sách mới do bổ sung một người dự thi hợp lệ. P2 vẫn có đủ chỗ cho danh sách cũ; chưa ai kiểm tra người mới về xung đột hoặc hỗ trợ. Ca thi chưa bắt đầu.

**Đầu ra:** Viết quyết định có/không cho công bố trực tiếp DC-02; liệt kê ba nhóm dữ liệu phải đối chiếu lại, điều kiện phải duyệt lại và cách giữ lịch sử V3/V4. Không tự kết luận P2 còn hợp lệ cho danh sách mới.

### Bài 3. Theo dõi sau công bố mà không tạo hai lịch

V4 của EX-03 đã hiệu lực hợp lệ, đổi phòng từ C1 sang C2 và không đổi giờ. Danh sách có 32 người nhận cần thông báo: 30 thông báo được kênh xác nhận đã giao, 2 thông báo thất bại; hai nhóm không trùng nhau. Không có dữ liệu đọc/xác nhận đã biết. Tài liệu coi thi đã dùng V4. Một trong hai người gửi lỗi có thông tin hỗ trợ cá nhân chỉ được phép chia sẻ cho người học đó và bộ phận phụ trách.

**Đầu ra:** Lập bảng theo dõi ba chỉ số đã biết/chưa biết với mẫu số thích hợp; thiết kế việc xử lý hai trường hợp lỗi, nội dung thông báo chung được phép hiển thị và dữ liệu phải gửi riêng. Trả lời có được cho riêng hai người tiếp tục theo V3 hoặc tự ghi vắng thi không.

### Bài 4. Chọn phương án tổng hợp khi phòng hỏng

Tiếp tục dùng chính sách giả định AM-EXAM-2027.1. Một sự kiện thi trên máy có 58 người, chưa bắt đầu thi, đang xếp 09:00–10:30 ngày 24/05/2027 tại phòng M1. M1 hỏng và không thể dùng.

Có ba phương án:

1. M2 có 60 máy khả dụng, trống 08:45–10:45 cùng ngày. Một người trong danh sách có bài thi khác kết thúc 08:45 tại cùng cơ sở.
2. M3 có 58 máy khả dụng, trống 12:45–14:45 cùng ngày. Ca đề xuất 13:00–14:30 không xung đột người học hoặc nguồn lực; cán bộ đã xác nhận. Một người học có quyết định hợp lệ đang chờ bổ sung vào danh sách, chưa được phân ca.
3. M4 có 64 máy khả dụng, trống 08:45–10:45 ngày 25/05. Ca đề xuất 09:00–10:30 không xung đột người học, cán bộ hoặc nguồn lực, kể cả người đang chờ bổ sung; tất cả đều không có yêu cầu hỗ trợ riêng.

Dự kiến công bố lúc 10:00 ngày 22/05/2027. Giả định các phương án đều đáp ứng các điều kiện khác không được nêu, và thay ngày nằm trong giới hạn kỳ thi. Không được tự loại người có quyền dự thi.

Hãy xác định:

- Phương án nào có thể chọn mà không cần ngoại lệ?
- Kiểm tra gì cho người đang chờ bổ sung?
- Ai phải phê duyệt và thời gian báo trước có đạt không?
- Sau công bố, người học nhận được gì và bản cũ được xử lý thế nào?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1.** Phương án: 40 người tại R2 có 42 máy, dư 2 máy; giữ 09:45–11:45 ngày 20/05, tổng 120 phút; công bố trước 72 giờ. Đạt ngưỡng báo trước 48 giờ, sức chứa và giãn cách trong dữ kiện; đổi phòng cùng ca thuộc Trưởng bộ phận Khảo thí. Trước phát hành cần phê duyệt đúng nội dung, xác nhận giữ R2/cán bộ, đối chiếu bản lịch và danh sách vẫn hiện hành rồi chuẩn bị thông báo V mới. Bốn người học lại đã nằm trong 40, không cộng thành 44 và không tạo thêm lần thi chỉ vì đổi phòng.

**Bài 2.** Không cho công bố trực tiếp DC-02 vì bản gốc V3 không còn là bản hiệu lực. Phải đối chiếu (1) V4 so với phương án DC-02 và nội dung phê duyệt, (2) danh sách mới cùng liên kết lần đăng ký/lần thi, lịch cá nhân và hỗ trợ của người bổ sung, (3) nguồn lực P2, cán bộ và khoảng giữ tương ứng. Nếu phương án cuối thay nội dung đã duyệt thì xin duyệt lại theo thẩm quyền; không dùng phê duyệt cũ để hợp thức hóa phạm vi mới. Giữ V3/V4 và yêu cầu DC-02 trong lịch sử; chỉ phát hành bản kế tiếp khi kiểm tra đạt. Chỗ dư trong danh sách cũ không chứng minh người mới không bị trùng thi.

**Bài 3.** Bảng theo dõi tối thiểu:

| Chỉ số | Giá trị | Ý nghĩa |
|---|---|---|
| Được xác nhận đã giao | 30/32 = 93,75% | Chỉ chứng minh giao theo dữ liệu kênh, không chứng minh đọc |
| Gửi thất bại, cần xử lý | 2/32 = 6,25% | Hai trường hợp phải có người phụ trách và kết quả gửi lại/chuyển kênh |
| Đã đọc hoặc xác nhận đã biết | Chưa xác định trên tập 32 người | Không có dữ liệu, không báo 0/32 hay 30/32 như số người thực sự đã biết |

Tạo hai việc liên hệ theo kênh được cơ sở cho phép, ghi lần thử, kết quả và xác nhận nếu chính sách yêu cầu; không bỏ theo dõi chỉ vì đã bấm gửi lại. Thông báo chung nêu EX-03, C1 → C2, giờ không đổi, V4 và nơi tra lịch cá nhân; hỗ trợ cá nhân chỉ gửi cho đúng người và bộ phận được phép. V4 vẫn là lịch hiệu lực chung, không duy trì V3 riêng cho hai người và không tự kết luận vắng thi từ lỗi giao thông báo, vì hiệu lực lịch và khả năng tiếp cận thông tin là hai vấn đề khác nhau.

**Bài 4.**

- **M2 không đạt theo quy tắc thông thường:** khoảng cách từ 08:45 đến 09:00 chỉ 15 phút, thấp hơn 30 phút.
- **M3 không đủ cho toàn bộ nhu cầu đã biết:** hiện tại 58 máy vừa đủ 58 người, nhưng thêm người có quyết định hợp lệ thành 59. Không thể dùng danh sách cũ để che nhu cầu này. Nếu muốn tổ chức theo nhiều nhóm, cần một phương án tổ chức và phê duyệt khác, không có trong ba lựa chọn.
- **M4 là phương án khả thi trong dữ kiện đề:** 59 người trên 64 máy, đủ 5 máy dự phòng; không phát sinh xung đột đã nêu.
- Kiểm tra người bổ sung về quyết định dự thi, đúng lần đăng ký/lần thi, danh sách, phân phòng và thông báo. Không tự tạo một lần đăng ký học phần mới.
- Đây là thay ngày, cần Trưởng phòng Đào tạo duyệt theo chính sách giả định.
- Từ 10:00 ngày 22/05 đến 09:00 ngày 25/05 là **71 giờ**, đạt 48 giờ. Cần giữ M4 trong 08:45–10:45 ngày 25/05.
- Trước công bố vẫn phải xác nhận lại nguồn lực, danh sách và bản lịch gốc. Bản mới nêu rõ ngày, ca và phòng; bản cũ được đánh dấu bị thay thế, còn lịch sử được giữ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể xác định toàn bộ người bị ảnh hưởng chỉ từ mã học phần?
2. Khi nào điều chỉnh phòng giữ nguyên lần thi, và khi nào phải chuyển sang quyết định học vụ khác?
3. Hai bài thi không chồng giờ có luôn đủ điều kiện xếp nối tiếp không? Vì sao khoảng giữ phòng có thể dài hơn ca thi?
4. Vì sao bản chính sách mới ban hành không mặc nhiên áp dụng cho mọi lần thi đang xếp?
5. Tranh một phòng thi cuối khác gì tranh suất cuối khi đăng ký lớp học phần? Danh sách chờ phân ca có thay thế kiểm tra ràng buộc không?
6. “Lịch có hiệu lực”, “thông báo đã giao” và “người học đã biết” khác nhau thế nào khi xử lý thông báo lỗi?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Một học phần có nhiều lớp trong nhiều kỳ, còn người học lại hoặc thi hoãn có thể được ghép từ các nhóm khác. Phải đi từ sự kiện, danh sách dự thi và liên kết lần đăng ký/lần thi; mã học phần không định danh đủ tập người.
2. Chỉ đổi địa điểm tổ chức trước khi thi, không đổi quyền hoặc cơ hội thi thì giữ các liên kết hiện có. Nếu đã có người thi hoặc quyết định cho thi bổ sung/thay thế, phải xác định hậu quả theo chính sách và quyết định có thẩm quyền, tránh sửa lịch để xóa lịch sử.
3. Không luôn đủ: còn giãn cách, di chuyển, hỗ trợ thêm thời gian và các giới hạn khác. Khoảng giữ phòng bao gồm chuẩn bị và thu bài, nên với quy tắc 15 phút trước/sau, ca 90 phút cần 120 phút phòng khả dụng.
4. Mỗi chính sách có phạm vi, ngày hiệu lực và điều khoản chuyển tiếp; nghĩa vụ học vụ còn có thể gắn chương trình của từng khóa. Phải ghi chính sách thực sự áp dụng cho trường hợp đó, không chỉ chọn số phiên bản lớn nhất.
5. Phòng là nguồn lực tổ chức một sự kiện trong khoảng thời gian, còn suất đăng ký gắn quyền tham gia một lớp học phần của người học. Chờ phân ca không tạo quyền đăng ký học phần và không miễn kiểm tra lịch cá nhân, sức chứa hay quyết định dự thi khi được xếp.
6. Hiệu lực thuộc bản lịch chính thức; đã giao là tín hiệu của kênh; đã biết cần bằng chứng xác nhận theo chính sách. Khi gửi lỗi phải theo dõi liên hệ lại, không tự phục hồi lịch cũ hoặc suy từ lỗi giao thành vắng thi, vì các trạng thái không đồng nhất.

</details>

## Checklist nghiệm thu

- [ ] Định danh sự kiện, kỳ học và danh sách dự thi; kiểm tra từng người gắn đúng lần đăng ký/lần thi, không cộng trùng người học lại.
- [ ] Ghi rõ cơ sở, chương trình áp dụng cho khóa khi liên quan, phiên bản chính sách, người duyệt và căn cứ ngoại lệ nếu có.
- [ ] Kiểm chứng số chỗ khả dụng theo hình thức thi và mọi hỗ trợ cá nhân, không dùng sức chứa danh nghĩa.
- [ ] Kiểm tra trùng lịch, giãn cách, di chuyển và thời gian báo trước; ghi kết quả theo quy tắc áp dụng thay vì kết luận chung “không trùng”.
- [ ] Xác nhận giữ phòng/cán bộ cho cả khoảng chuẩn bị–thi–thu bài, xử lý các tranh chấp nguồn lực hoặc nhóm thay đổi phụ thuộc.
- [ ] Đối chiếu bản gốc và phiên bản danh sách ngay trước phát hành; dừng công bố và kiểm tra lại nếu đã thay đổi trong lúc chờ duyệt.
- [ ] Đối chiếu ca, phòng và phạm vi sắp công bố với nội dung được duyệt; không triển khai thay đổi ngoài thẩm quyền.
- [ ] Hiển thị bản hiệu lực, thời điểm áp dụng và bản bị thay thế; giữ lịch sử, đồng bộ tài liệu tại điểm thi và nhận diện bản xuất cũ.
- [ ] Kiểm tra thông báo đủ sự kiện, giờ, ngày, phòng, múi giờ, phần thay đổi và nơi tra cứu; chỉ phân phối thông tin cá nhân đúng người được phép.
- [ ] Giao người xử lý các thông báo lỗi/chưa xác nhận theo chính sách, tài liệu cũ cần thu hồi và sự cố còn mở; xác nhận điểm thi dùng đúng bản trước khi khép hồ sơ.
- [ ] Xác nhận không tự đổi nghĩa vụ dự thi, điểm, hồ sơ phúc khảo, công nhận tín chỉ hoặc mốc tốt nghiệp ngoài quyết định đã được cho phép.

## Ghi nhớ

Điểm cốt lõi: **điều chỉnh lịch thi là thay đổi có kiểm soát đối với một cam kết tổ chức, không phải sửa vài ô ngày giờ**. Kết quả chỉ đáng tin khi lịch mới khả thi, đúng thẩm quyền, giữ đúng danh tính các lần thi, có phiên bản hiệu lực rõ ràng và được triển khai tới đúng người.

## Tài liệu tham khảo

Các nguồn sau phục vụ đối chiếu phạm vi và cách đặc tả quy trình; không thay thế quy chế của cơ sở đang phân tích. Những ngưỡng 48 giờ, 30 phút, 15 phút và các cấp duyệt trong bài chỉ thuộc AM-EXAM-2027.1 giả định. Với nguồn dẫn về trang gốc, tra theo đúng tên tài liệu và ghi lại phiên bản dùng trong hồ sơ.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu văn bản và tình trạng áp dụng trên [Cổng Bộ Giáo dục và Đào tạo](https://moet.gov.vn/); dùng để đối chiếu ranh giới giữa tổ chức đánh giá, quy chế của cơ sở và quyết định học vụ, không suy ra một thời hạn đổi lịch chung từ ví dụ.
2. **University College London, Academic Manual, Chapter 4: Assessment Framework for Taught Programmes**. Tra cứu khung tổ chức và quản lý đánh giá tại [UCL Academic Manual](https://www.ucl.ac.uk/academic-manual/); dùng làm nguồn so sánh cách quy định trách nhiệm và xử lý tình huống đánh giá tại một cơ sở cụ thể, không chuyển quy tắc UCL thành chính sách An Minh.
3. **University of Oxford, Examination Regulations**. Tra cứu quy định thi và phiên bản tương ứng tại [cổng Examination Regulations chính thức](https://examregs.admin.ox.ac.uk/); dùng đối chiếu cách xác định đối tượng, thẩm quyền và điều kiện tổ chức thi theo từng quy định, không coi quy định của Oxford áp dụng cho mọi trường.
