# Mã hóa thông tin định tính và gom nhóm bằng affinity mapping

Sau khảo sát, BA có thể có hàng chục trang ghi chú, lời kể, ảnh màn hình và câu hỏi mở. Nếu chuyển ngay từng câu thành yêu cầu, nhóm dễ xây theo một đề xuất riêng lẻ hoặc đếm một vấn đề nhiều lần. Nếu chỉ tóm tắt bằng cảm nhận, những trường hợp trái chiều và bằng chứng quan trọng có thể biến mất.

Mã hóa thông tin định tính giúp gắn nhãn ý nghĩa cho dữ liệu để tìm lại và so sánh. Affinity mapping, hay gom nhóm theo sự gần nhau về ý nghĩa, giúp tổ chức các đơn vị thông tin thành những nhóm có thể giải thích. Hai kỹ thuật hỗ trợ tổng hợp phát hiện, nhưng không tự chứng minh nguyên nhân, mức phổ biến hoặc thứ tự ưu tiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuẩn bị dữ liệu có nguồn trước khi mã hóa và gom nhóm.
- Tách đơn vị ý nghĩa, gắn một hoặc nhiều mã với định nghĩa rõ.
- Lập sổ mã và cập nhật khi xuất hiện nội dung khác cách hiểu ban đầu.
- Gom nhóm bằng affinity mapping mà vẫn giữ bối cảnh, khác biệt và trường hợp phản chứng.
- Chuyển nhóm dữ liệu thành phát hiện có bằng chứng, giới hạn và bước kiểm chứng tiếp theo.

## 1. Mã, nhóm và phát hiện là các cấp khác nhau

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Đơn vị thông tin | Đoạn dữ liệu đủ ngữ cảnh để diễn đạt một ý có thể phân tích. | “Khi bị trả lại, tôi không biết phải làm gì tiếp.” |
| Mã | Nhãn mô tả hoặc diễn giải một khía cạnh của đơn vị. | `KHONG_RO_BUOC_TIEP`. |
| Nhóm gần nghĩa | Tập đơn vị/mã cùng một vấn đề hoặc cơ chế liên quan. | Hiểu và hành động theo thông báo. |
| Chủ đề phân tích | Cách giải thích một mẫu có ý nghĩa cho câu hỏi nghiên cứu. | Trạng thái và thông báo chưa luôn giúp người đề nghị biết hành động tiếp theo. |
| Phát hiện | Nhận định có căn cứ, phạm vi, giới hạn và ý nghĩa đối với quyết định. | Một số người trong mẫu chưa phân biệt trạng thái phân công với chấp thuận; cần xác minh nhãn, nguồn trạng thái và cách hướng dẫn. |

Tên nhóm như “giao diện” hoặc “quy trình” có thể là điểm bắt đầu nhưng thường quá rộng. Nó chưa nói người dùng gặp gì, trong điều kiện nào và vì sao điều đó quan trọng.

Cũng không nên đặt tên nhóm bằng giải pháp như “xây thông báo tự động” nếu dữ liệu mới cho thấy người dùng chưa hiểu bước tiếp theo. Nhóm dữ liệu mô tả vấn đề; giải pháp cần được phân tích sau.

## 2. Chuẩn bị dữ liệu trước khi dán thẻ

### 2.1. Giữ nguồn và loại thông tin

Mỗi đoạn cần liên kết được với nguồn, vai trò hoặc nhóm, thời điểm, ngữ cảnh và giới hạn. Giảm chi tiết nhận diện khi không cần, nhưng không cắt mất điều kiện làm thay đổi ý nghĩa.

Phân loại ban đầu:

| Loại | Cách dùng |
|---|---|
| Lời kể hoặc trích đoạn phỏng vấn | Phân tích trải nghiệm, cách hiểu và cách giải thích của người tham gia. |
| Quan sát | Ghi hành động nhìn thấy trong điều kiện cụ thể; kiểm tra bối cảnh cùng nguồn đối chiếu. |
| Dữ liệu/nhật ký đã kiểm tra | Hỗ trợ khẳng định về sự kiện trong phạm vi nguồn cùng chất lượng đã biết. |
| Quy tắc được xác nhận | Căn cứ đánh giá hành vi, không phải một ý kiến cần thắng số phiếu. |
| Đề xuất giải pháp | Dữ liệu về lựa chọn người nói hình dung; cần làm rõ nhu cầu, giá trị và tính phù hợp. |
| Giả thuyết của BA | Cách giải thích cần kiểm chứng; không trộn như phát biểu người tham gia hoặc dữ kiện. |

Nếu một ghi chú chỉ là BA viết lại cùng đoạn phỏng vấn, nó không tạo thêm bằng chứng độc lập. Cần giữ liên kết và nhận diện bản tóm tắt để tránh đếm trùng.

### 2.2. Chọn đơn vị ý nghĩa

Một thẻ nên có một ý đủ rõ, nhưng vẫn giữ ngữ cảnh cần thiết. Không nhất thiết một câu là một thẻ: một câu có thể có hai ý; hai câu có thể cùng một ý.

Ví dụ:

> “Tôi không biết cần giấy gì, và sau khi gửi cũng không biết đang chờ ai.”

Có thể tách thành:

- `N01a`: chưa rõ chứng từ cần chuẩn bị.
- `N01b`: chưa rõ người đang phụ trách sau khi gửi.

Cả hai liên kết về cùng đoạn nguồn N01 và cùng người. Không đếm thành hai người hoặc hai nguồn độc lập. Nếu câu còn nêu một điều kiện như “chỉ với loại chi mới”, phải giữ điều kiện đó trên thẻ hoặc liên kết ngữ cảnh.

Một đoạn có thể được gắn nhiều mã nếu cần. Việc nhân bản thẻ để đặt ở hai nhóm phải giữ cùng mã nguồn và không tạo số lần xuất hiện giả.

## 3. Chọn cách mã hóa phù hợp câu hỏi

### Mã hóa từ dữ liệu

Đọc dữ liệu, đặt nhãn theo những ý xuất hiện, rồi điều chỉnh khi so sánh thêm. Cách này giúp nhận ra điều chưa dự kiến, chẳng hạn một nhóm không thiếu hướng dẫn mà thiếu đầu mối cung cấp chứng từ.

### Mã hóa theo khung có trước

Dùng các nhóm câu hỏi hoặc khái niệm đã xác định, chẳng hạn đầu vào, phân cấp, trạng thái, đo lường. Cách này giúp kiểm tra phạm vi, nhưng có nguy cơ ép mọi đoạn vào khung hoặc bỏ nội dung không khớp.

### Kết hợp có ghi nhận

Có thể bắt đầu bằng khung sơ bộ, đồng thời cho phép tạo mã mới, sửa định nghĩa hoặc để mục chưa phân loại. Cần nêu cách làm và giữ lý do thay đổi.

Không có một mã duy nhất đúng cho mọi dữ liệu. Chất lượng nằm ở mức phù hợp với câu hỏi, định nghĩa nhất quán, nguồn truy vết và cách xử lý khác biệt. Mã không được thay thế nguyên văn hoặc ngữ cảnh nguồn.

## 4. Lập sổ mã đủ rõ để cùng sử dụng

| Trường | Mục đích |
|---|---|
| Mã và tên | Tham chiếu ổn định, diễn đạt ý chính. |
| Định nghĩa | Cho biết khía cạnh nào đang được mã hóa. |
| Điều kiện dùng | Trường hợp nào thuộc mã. |
| Điều kiện không dùng | Phân biệt với mã gần nghĩa, tránh ôm mọi nội dung. |
| Ví dụ và nguồn | Minh họa một đoạn phù hợp, giữ liên kết. |
| Mã liên quan | Quan hệ gần nghĩa hoặc cần mã hóa kèm. |
| Phiên bản/ghi chú | Cách định nghĩa đã đổi và dữ liệu nào cần xem lại. |

Ví dụ sổ mã sơ bộ:

| Mã | Định nghĩa và điều kiện dùng | Không dùng cho |
|---|---|---|
| `CHUA_RO_CHUNG_TU` | Không xác định được loại/chứng từ cần chuẩn bị trong ngữ cảnh đã kể. | Đã biết danh mục nhưng chưa lấy được từ bên khác. |
| `THIEU_DAU_MOI` | Không rõ ai cung cấp, xác nhận hoặc xử lý một phần việc. | Biết người phụ trách nhưng chưa có phản hồi. |
| `KHONG_RO_TRANG_THAI` | Không hiểu trạng thái hiện tại hoặc khác biệt giữa các nhãn. | Biết trạng thái nhưng không biết hành động cần làm. |
| `KHONG_RO_BUOC_TIEP` | Không biết cần làm gì sau một kết quả/thông báo. | Chỉ không biết phiếu đang ở đâu. |
| `NHAP_LAI` | Phải nhập lại thông tin đã có theo lời kể/quan sát. | Mọi thao tác nhập mới hoặc cập nhật dữ liệu thật sự thay đổi. |
| `SAI_PHAN_CAP` | Hành vi phân cấp không khớp quy tắc khi đủ căn cứ đối chiếu. | Phiếu chưa đủ điều kiện lọt vào hàng duyệt, cần mã riêng về kiểm soát đầu vào. |
| `KHONG_KHOP_MOC_DO` | Ý nghĩa sự kiện nguồn có thể không khớp phép đo dự kiến. | Chỉ thiếu trường hoặc thiếu bản ghi mà chưa có vấn đề về nghĩa. |

Các mã này phục vụ tình huống bài học, chưa phải một bộ chuẩn cho mọi dự án. Khi dữ liệu cho thấy cần tách hoặc gộp mã, ghi quyết định, cập nhật định nghĩa và xem lại các đoạn đã gắn mã liên quan.

### Khi có nhiều người mã hóa

Có thể cùng mã một phần dữ liệu, so sánh chỗ khác nhau rồi làm rõ định nghĩa. Bất đồng có thể chỉ ra mã mơ hồ, thiếu bối cảnh hoặc các cách diễn giải cần giữ. Không dùng đa số để xóa một cách hiểu có căn cứ.

Không cần biến mọi bài tổng hợp nhỏ thành một bài tính độ đồng thuận. Cần mức rà soát phù hợp tác động, giữ lý do và không giả vờ rằng sự thống nhất giữa người mã hóa tự chứng minh dữ liệu đúng.

## 5. Thực hiện affinity mapping

Affinity mapping tổ chức các thẻ theo sự liên hệ có ý nghĩa đối với câu hỏi phân tích. Có thể làm trên bảng vật lý hoặc công cụ được phép; không cần dữ liệu nhận diện thật nếu thẻ đã đủ ngữ cảnh.

Một trình tự:

1. Chuẩn bị thẻ có mã, nội dung, loại thông tin và liên kết nguồn.
2. Đọc trước hoặc dành thời gian để mọi người làm quen dữ liệu.
3. Gom các thẻ gần nghĩa, chưa cần ép vào một danh mục giải pháp có sẵn.
4. So sánh trong nhóm: chúng thật sự nói cùng điều gì, khác ở điều kiện nào?
5. Đặt tên nhóm bằng một phát biểu mô tả ý nghĩa.
6. Tách nhóm quá rộng, nối các nhóm liên quan, giữ thẻ chưa khớp để xem lại.
7. Kiểm tra trường hợp trái chiều và các thẻ có thể bị bỏ sót.
8. Viết phát hiện cùng bằng chứng, giới hạn và câu hỏi tiếp theo.

```mermaid
flowchart LR
    A[Dữ liệu có nguồn] --> B[Đơn vị ý nghĩa]
    B --> C[Mã và định nghĩa]
    C --> D[Nhóm gần nghĩa]
    D --> E[So sánh khác biệt, phản chứng]
    E --> F[Phát hiện có căn cứ]
    F --> G[Kiểm chứng và lựa chọn hành động]
```

Trình tự có thể lặp. Một nhóm khó đặt tên có thể chứa nhiều cơ chế khác nhau hoặc đang trộn dữ kiện với suy luận.

### Không để bố cục quyết định ý nghĩa

Thẻ nằm gần nhau vì vừa có chỗ trống không làm chúng thành một nhóm phân tích. Tên “vấn đề người dùng” quá rộng cũng có thể che khác biệt giữa thiếu kiến thức, dữ liệu không đủ và quy tắc thực thi sai.

Một nhóm nhỏ hoặc một thẻ đơn lẻ vẫn có thể quan trọng. Ví dụ một bằng chứng sai cấp tại ngưỡng tiền không cần nhiều người nhắc lại mới đáng xử lý. Giữ thẻ ngoài nhóm khi cần, kèm câu hỏi; không xóa để sơ đồ gọn.

## 6. Giữ trường hợp phản chứng và các cách hiểu khác

Nếu ba người nói khó tìm hướng dẫn nhưng một người tìm được dễ dàng, không được bỏ người thứ tư để chủ đề trông nhất quán. Cần tìm điều kiện: họ dùng đường dẫn khác, loại phiếu quen, được hỗ trợ hay tài khoản có quyền khác?

Trường hợp trái chiều có thể:

- Thu hẹp phạm vi phát hiện.
- Chỉ ra một cách làm hiệu quả cần học.
- Tạo nhóm con theo tình huống.
- Bác bỏ một khẳng định tuyệt đối.
- Chỉ ra dữ liệu chưa đủ để chọn một cách giải thích.

Câu “không ai tìm được hướng dẫn” bị bác bỏ nếu có trường hợp xác thực tìm được. Nhưng một người tìm được không chứng minh hướng dẫn đã phù hợp với mọi nhóm. Cần viết kết luận vừa phạm vi.

### Đếm khi cần, nhưng nói rõ đang đếm gì

Có thể đếm người, nguồn, đoạn được mã hóa, ca quan sát hoặc giao dịch. Các đơn vị khác nhau trả lời câu hỏi khác nhau. Một người nói ba lần không phải ba người; một đoạn gắn hai mã không phải hai nguồn độc lập.

Nếu mẫu định tính được chọn để khám phá, số người nhắc giúp mô tả mẫu, chưa tự đại diện cho tỷ lệ toàn tổ chức. Cần giữ cả mức nghiêm trọng, bối cảnh và giới hạn. Không xếp ưu tiên chỉ bằng số lượng thẻ trên bảng.

## 7. Từ nhóm dữ liệu đến phát hiện dùng được

Một mẫu phát hiện:

```text
Phát hiện:
Nhóm/tình huống và phạm vi:
Các bằng chứng, mã nguồn:
Điểm giống, khác và trường hợp phản chứng:
Mức chắc chắn và điều chưa biết:
Tác động có căn cứ hoặc rủi ro cần kiểm tra:
Câu hỏi/giả thuyết tiếp theo:
Người hoặc nguồn xác minh, quyết định được hỗ trợ:
```

Ví dụ: “Trong một số lời kể của người ít dùng, chuẩn bị chứng từ chưa rõ; một người khác tìm được hướng dẫn ngay lần đầu. Cần đối chiếu loại phiếu, đường truy cập và nội dung hướng dẫn trước khi kết luận vấn đề chung”. Phát hiện này giữ được khác biệt và dẫn đến hành động kiểm chứng.

Không nhảy từ nhóm “không rõ trạng thái” sang yêu cầu “gửi thông báo mỗi giờ” mà chưa xem nguồn trạng thái, thời điểm cập nhật, quyền xem và khả năng thông báo tạo nhiễu. Affinity mapping tổ chức bằng chứng; lựa chọn giải pháp cần phân tích thêm.

## 8. Căn cứ cho tình huống duyệt phiếu

Dữ kiện giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc; phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân công chưa có nghĩa chấp thuận khoản chi.

Quy tắc là căn cứ đối chiếu, không phải thẻ ý kiến có thể bị gộp hoặc bỏ theo số lượng. Một đề xuất “tự chấp thuận tất cả” phải được nhận diện là phương án người nói nêu, chưa phải yêu cầu được duyệt hoặc quy tắc hiện hành.

Có thể định nghĩa đo trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu, sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Mốc có quyết định còn gồm xử lý; mốc mở danh sách chưa tự phản ánh bắt đầu xem xét. Mã hóa lời kể về “chờ lâu” giúp tìm chủ đề, không tự cung cấp thời gian trung bình hoặc nguyên nhân chờ.

## 9. Bài thực hành: mười hai thẻ có phải mười hai bằng chứng độc lập?

### Đề bài và dữ liệu giả lập

Các thẻ dưới đây thuộc cùng đợt khảo sát duyệt phiếu. Mã người U1–U6 chỉ dùng phân biệt nguồn; các thẻ đã giảm thông tin nhận diện. Quy tắc mục 8 đã được xác nhận, độc lập với ý kiến trong bảng.

| Thẻ | Nguồn và nội dung |
|---|---|
| N01 | INT-01, U1: “Tôi không biết cần giấy gì; sau khi bị trả lại cũng không biết phải làm bước nào.” |
| N02 | Ghi chú BA tóm tắt đúng cùng đoạn INT-01 của N01: “U1 chưa rõ chứng từ và bước bổ sung.” Không có dữ kiện mới. |
| N03 | INT-02, U2: “Màn hình ghi đã duyệt, tôi tưởng là đã chấp thuận; hỏi ra mới biết chỉ đã phân công.” Chưa kiểm tra màn hình. |
| N04 | OBS-01: Phiếu P01 25 triệu thiếu chứng từ được phân giám đốc. Dữ liệu và thời điểm phân đã được đối chiếu. |
| N05 | LOG-01: Phiếu P02 đúng 20 triệu, đủ chứng từ được phân trưởng bộ phận. Nguồn cùng quy tắc đã được đối chiếu. |
| N06 | INT-03, U3: “Mỗi tuần tôi nhập lại cùng thông tin đơn vị ở nhiều phiếu.” Chưa quan sát phần nhập lại. |
| N07 | INT-04, U4: “Tôi mở được hướng dẫn và chuẩn bị đủ ngay lần đầu; tôi dùng đường dẫn ở trang nội bộ.” |
| N08 | INT-05, U5: “Tôi biết cần tài liệu gì, nhưng không biết đơn vị nào phải cung cấp phần còn thiếu.” |
| N09 | INT-03, U3: “Tôi muốn hệ thống tự chấp thuận mọi phiếu để bớt thao tác.” Chưa làm rõ nhu cầu sâu hơn hoặc thẩm quyền. |
| N10 | OBS-02, U2: Phiếu số tiền 0 bị báo không hợp lệ và chưa có phân công; đúng ngữ cảnh được quan sát. |
| N11 | BA ghi: “Mọi chậm trễ đều do phân sai cấp.” Chưa có nguồn hoặc dữ liệu phân tách thời gian. |
| N12 | INT-06, U6 là đầu mối dữ liệu: “Trường hiện gắn nhãn bắt đầu xem xét được ghi khi người duyệt mở danh sách.” Cần kiểm tra đặc tả và nhật ký thực tế. |

Thực hiện:

1. Chuẩn hóa thẻ: nhận diện trùng nguồn, thẻ nhiều ý, lời kể, quan sát/dữ kiện, đề xuất và giả thuyết.
2. Lập sổ ít nhất sáu mã với định nghĩa và điểm không dùng.
3. Gắn mã phù hợp, giữ liên kết về thẻ gốc; không bắt mọi thẻ vào cùng một loại phát hiện.
4. Gom thành các nhóm gần nghĩa, nêu nhóm nào không nên gộp chỉ vì đều có chữ “chứng từ” hoặc “duyệt”.
5. Giữ N07, N10 như trường hợp đối chiếu; giải thích chúng thay đổi kết luận thế nào và chưa chứng minh được điều gì.
6. Viết ba phát hiện có nguồn, giới hạn và bước kiểm chứng tiếp.
7. Phản biện kết luận “có 12 bằng chứng cho thấy toàn bộ quy trình sai, cần xây ứng dụng tự duyệt”.

Hãy tự mã hóa và gom nhóm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Chuẩn hóa không tạo bằng chứng giả**

N01 có thể tách N01a về chứng từ, N01b về bước tiếp; cả hai vẫn từ cùng U1 và đoạn INT-01. N02 là bản tóm tắt cùng nguồn, giữ làm liên kết nhưng không tính là bằng chứng độc lập bổ sung.

N03, N06–N09, N12 là lời kể/đề xuất cần đúng cách dùng. N04, N05, N10 có dữ kiện đã được đối chiếu trong phạm vi bài. N09 là phương án muốn có, chưa phải hành vi hệ thống hoặc yêu cầu được chấp thuận. N11 là giả thuyết tuyệt đối chưa có căn cứ; không mã hóa nó như lời kể của người dùng.

Không phải mọi khác biệt về loại thông tin đòi hỏi tách bảng riêng, nhưng thẻ phải giữ nhãn để tránh dùng sai mức chắc chắn.

**2. Ví dụ gắn mã**

| Thẻ/đơn vị | Mã hoặc cách quản lý phù hợp |
|---|---|
| N01a | `CHUA_RO_CHUNG_TU`. |
| N01b | `KHONG_RO_BUOC_TIEP`. |
| N02 | Đánh dấu tóm tắt trùng INT-01, không tạo lượt chứng cứ độc lập. |
| N03 | `KHONG_RO_TRANG_THAI`, kèm nhãn lời kể cần kiểm tra. |
| N04 | `LOT_DAU_VAO` — phiếu thiếu chứng từ vẫn được phân cấp. |
| N05 | `SAI_PHAN_CAP` — đủ điều kiện nhưng sai ngưỡng. |
| N06 | `NHAP_LAI`, mức căn cứ là lời kể. |
| N07 | `HUONG_DAN_DUNG_DUOC` hoặc trường hợp đối chiếu cho chủ đề hướng dẫn. |
| N08 | `THIEU_DAU_MOI`, không gộp thành chưa biết danh mục. |
| N09 | `DE_XUAT_TU_CHAP_THUAN`, cùng câu hỏi cần làm rõ nhu cầu và giới hạn. |
| N10 | `CHAN_TIEN_KHONG_HOP_LE` trong ca quan sát, trường hợp đối chiếu. |
| N11 | Danh sách giả thuyết cần kiểm tra/bác bỏ, không dùng như bằng chứng. |
| N12 | `KHONG_KHOP_MOC_DO`, dưới dạng lời kể nguồn dữ liệu cần kiểm chứng. |

Các tên mã có thể khác. Điều quan trọng là định nghĩa, phạm vi, loại nguồn và khả năng quay lại đoạn gốc. Mã `LOT_DAU_VAO` không dùng cho mọi sai cấp; mã `SAI_PHAN_CAP` trong bài chỉ dùng khi phiếu đủ điều kiện.

**3. Một cách gom nhóm**

- Chuẩn bị và bổ sung: N01a, N01b, N07, N08 có liên hệ nhưng nên giữ các nhánh về danh mục, bước tiếp và đầu mối.
- Hiểu trạng thái: N03, liên hệ với các khái niệm phân công/xem xét/chấp thuận; không gộp mọi nội dung có chữ duyệt thành một lỗi.
- Kiểm soát và phân cấp: N04, N05, N10, giữ riêng điều kiện đầu vào với cấp duyệt và trường hợp đúng.
- Công sức thao tác: N06; N09 có thể liên kết như phương án người nói hình dung, không lấy nó làm tên hoặc kết luận của nhóm.
- Khả năng đo: N12, liên hệ N11 như câu hỏi về căn cứ, không biến giả thuyết thành dữ liệu chứng minh.

Có thể dùng một cấu trúc khác nếu giải thích rõ. Một thẻ xuất hiện ở nhiều liên kết vẫn giữ cùng mã và không được đếm nhiều lần như các nguồn khác nhau.

**4. Trường hợp đối chiếu**

N07 phản bác khẳng định “không ai tìm được hướng dẫn” nếu dùng đúng phạm vi. Nó gợi kiểm tra đường truy cập, loại phiếu và mức kinh nghiệm; chưa chứng minh mọi hướng dẫn đều tốt hoặc lời U1 sai.

N10 cho thấy một ca số tiền 0 được chặn đúng. Nó không xóa lỗi chứng từ của N04 hoặc lỗi ngưỡng của N05, cũng không chứng minh mọi số tiền không hợp lệ, mọi kênh và mọi bản hệ thống đều đúng.

**5. Ba phát hiện minh họa**

Một số khó khăn chuẩn bị/bổ sung có cơ chế khác nhau: U1 chưa rõ danh mục và bước tiếp (N01), U5 biết danh mục nhưng chưa rõ đầu mối (N08); U4 tìm hướng dẫn thuận lợi (N07). Cần đối chiếu loại phiếu, thông báo, đường truy cập và trách nhiệm trước khi chọn một giải pháp chung.

Có hai sai lệch nghiệp vụ riêng đã có căn cứ trong mẫu: phiếu thiếu chứng từ lọt vào hàng duyệt (N04), phiếu đúng 20 triệu đủ chứng từ phân sai cấp (N05). Cần xử lý cùng chủ quy trình/nhóm thực hiện, xác minh cơ chế và kiểm tra lại trên đúng bản; dữ liệu không cho tỷ lệ toàn bộ hoạt động.

Khả năng hiểu và đo mốc chưa đủ rõ: N03 cho thấy một lời kể nhầm phân công với chấp thuận; N12 cho thấy mốc có nhãn bắt đầu xem xét có thể đang phản ánh mở danh sách. Cần xem màn hình, định nghĩa và nhật ký với các vai trò phù hợp; chưa kết luận mọi báo cáo đều sai.

**6. Phản biện kết luận quá mức**

Mười hai thẻ không phải mười hai bằng chứng độc lập: có bản tóm tắt trùng, một thẻ nhiều ý, đề xuất giải pháp và giả thuyết không có nguồn. Các ca đúng và khác biệt phải được giữ. Mẫu định tính này không chứng minh toàn bộ quy trình sai hoặc mức phổ biến của từng hiện tượng.

“Xây ứng dụng tự duyệt” là một lựa chọn chưa được phân tích, còn “tự chấp thuận mọi phiếu” không có thẩm quyền hay quy tắc cho phép trong dữ kiện. Cần giữ đúng kiểm tra số tiền, chứng từ và ngưỡng; làm rõ nhu cầu giảm thao tác, sửa sai lệch cùng đánh giá phương án phù hợp. Việc tổng hợp phải đưa nhóm đến kết luận vừa bằng chứng và câu hỏi tiếp theo, không chỉ biến nhiều thẻ thành một lý do có vẻ lớn để xây giải pháp đã muốn từ đầu.