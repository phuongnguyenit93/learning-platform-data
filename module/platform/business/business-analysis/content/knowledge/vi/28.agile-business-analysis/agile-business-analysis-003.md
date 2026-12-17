# Kết hợp discovery và delivery để giảm khoảng cách hiểu biết

## 1. Mục tiêu của việc kết hợp

Một nhóm có thể hoàn thành đúng tài liệu mà vẫn tạo ra kết quả không phù hợp. Người dùng nói “đủ chứng từ” theo nghĩa đã được xác minh; biểu mẫu dùng nghĩa có tệp; lập trình viên nhận một trường có tên `hasAttachment`; người kiểm thử chỉ thử tệp được tải lên thành công. Mỗi người làm đúng theo cách hiểu riêng, nhưng toàn hành trình có thể chọn cấp duyệt quá sớm.

Kết hợp discovery và delivery nhằm làm cho các cách hiểu đó được nhìn thấy, được kiểm tra và được cập nhật cùng bằng chứng. Đích đến không phải tạo thêm một nhóm viết yêu cầu, mà là giảm khả năng xây đúng một điều chưa được hiểu đủ.

Sau bài này, bạn có thể:

- phân biệt câu hỏi cần học với công việc tạo và vận hành giải pháp;
- nhận diện khoảng cách hiểu biết giữa người dùng, nghiệp vụ, thiết kế, kỹ thuật, kiểm thử và vận hành;
- tổ chức discovery và delivery có trao đổi hai chiều trong cùng mục tiêu;
- chuyển kết quả học thành quyết định, phạm vi, ví dụ và bằng chứng nghiệm thu;
- xử lý điều mới phát hiện trong khi xây mà không tự thay quy tắc;
- dùng dữ liệu chờ, sai cấp và log thiếu để quyết định học hoặc sửa tiếp.

**Quy ước:** tình huống, mã, cơ chế, nhóm người, kết quả thử và số liệu bổ sung trong bài đều là giả lập hoặc đề xuất học tập. Bài không ghi nhận một cuộc phỏng vấn, kiểm thử hay triển khai thật. Khi áp dụng, cần thay bằng nguồn và bằng chứng của tổ chức. Các dữ kiện bắt buộc của tình huống phiếu được nêu riêng tại mục 4.

## 2. Hai loại công việc cùng phục vụ một kết quả

### 2.1. Discovery: tìm hiểu để ra quyết định

Discovery là công việc làm rõ vấn đề, nhu cầu, điều kiện, giả định và các lựa chọn trước hoặc trong khi đầu tư vào giải pháp. Câu hỏi điển hình:

- vấn đề đang xảy ra với ai, trong hoàn cảnh nào;
- kết quả nào có ích và vì sao;
- chúng ta đang coi điều gì là đúng nhưng chưa có bằng chứng;
- phương án này có dễ hiểu, khả thi và vận hành được không;
- có cách nhỏ hơn để học cùng điều đó không;
- bằng chứng nào sẽ khiến nhóm tiếp tục, sửa, bỏ hoặc chưa kết luận.

Discovery có thể dẫn tới một quyết định xây, thử thêm, đổi giải pháp hoặc không xây. Số lượng tính năng đưa sang phát triển không phải thước đo duy nhất của công việc này.

### 2.2. Delivery: tạo kết quả có thể dùng và thu phản hồi

Delivery gồm công việc tạo, tích hợp, kiểm tra, đưa vào sử dụng và hỗ trợ kết quả trong phạm vi được giao. Nó trả lời các câu hỏi như:

- luồng thực thi có đúng quy tắc và hợp đồng dữ liệu không;
- các hệ thống có tạo đúng hành động, trạng thái và dấu vết không;
- người sử dụng có nhận được kết quả cần thiết không;
- chất lượng và khả năng vận hành đã đáp ứng phạm vi sử dụng chưa;
- sau khi dùng, có điều gì khác với điều đã dự đoán.

Delivery cũng tạo hiểu biết: một thử nghiệm tích hợp có thể cho thấy nguồn dữ liệu không có nghĩa như tài liệu; quan sát sử dụng có thể cho thấy một bước bổ sung khó hiểu. Hiểu biết mới phải quay lại quyết định và backlog, không chỉ nằm trong một cuộc trao đổi riêng.

### 2.3. Không phải hai đội bàn giao cho nhau

Cách gọi dual-track thường được dùng cho công việc học và xây diễn ra có liên hệ. SVPG nhấn mạnh trách nhiệm discovery và delivery thuộc cùng một nhóm sản phẩm liên chức năng, có sự tham gia qua lại của các chuyên môn. Xem [SVPG — Discovery–Delivery](https://www.svpg.com/discovery-delivery/).

Hai loại công việc không buộc phải có số người bằng nhau, lịch giống nhau hoặc discovery luôn đi trước đúng một sprint. Có ý tưởng bị bỏ sau một buổi tìm hiểu; có bất định cần nhiều lần thử; có chi tiết chỉ lộ ra khi tích hợp. Điều quan trọng là nhóm cùng thấy vấn đề, dữ kiện, quyết định và giới hạn của điều đã biết.

Bài [SVPG — Dual-Track Agile](https://www.svpg.com/dual-track-agile/) cũng giải thích tính cộng tác và song hành của cách làm, đồng thời có cập nhật về nguy cơ quá tập trung vào tên quy trình. Vì vậy, đừng đánh giá cách kết hợp chỉ bằng việc công cụ có hai bảng hay không.

Discovery không kết thúc vĩnh viễn khi có tài liệu. Delivery cũng không phải một phép thử được miễn điều kiện chất lượng. Nếu đưa công việc thật qua giải pháp, quy tắc, quyền và trách nhiệm áp dụng cho công việc đó vẫn cần được đáp ứng.

## 3. Nhìn thấy khoảng cách hiểu biết

### 3.1. Khoảng cách thường nằm ở đâu?

| Khoảng cách | Biểu hiện trong luồng phiếu | Cách làm rõ có thể dùng |
|---|---|---|
| Vấn đề và kết quả | người đặt hàng muốn dashboard, người xử lý cần biết phiếu nào chưa đủ điều kiện | quan sát công việc, hỏi tình huống và quyết định cần hỗ trợ |
| Thuật ngữ nghiệp vụ | “đủ” bị dùng cho cả có tệp và đã xác minh | từ vựng chung, ví dụ phản ví dụ, người sở hữu xác nhận |
| Quy tắc và ngoại lệ | có người cho rằng đúng 20 triệu vẫn là trưởng bộ phận | nguồn quy tắc và bộ ca biên |
| Dữ liệu và tích hợp | một trường boolean không biểu diễn được chưa rõ/đã kiểm tra | đọc hợp đồng với bên cung cấp, thử dữ liệu và lỗi |
| Thiết kế và hành vi | người dùng thấy nút gửi nhưng không hiểu cần bổ sung gì | thử nhiệm vụ với prototype, quan sát hành vi |
| Thực thi và nghiệm thu | bảng chọn cấp đúng nhưng API vẫn tạo việc cho phiếu thiếu chứng từ | kiểm tra xuyên luồng và hành động phát sinh |
| Vận hành và trách nhiệm | cấp đúng nhưng không có người được giao nhận việc | xác minh vai trò, lịch và cách bàn giao |
| Số đo và ý nghĩa | lấy thời điểm phê duyệt xong làm bắt đầu xử lý | định nghĩa mốc, kiểm tra log và đối soát mẫu |

Không quy mọi khoảng cách thành “BA viết thiếu”. Có thể nguồn chưa rõ, các bên dùng khác khái niệm, cơ chế thực thi khác dự kiến hoặc hiểu biết mới xuất hiện. Cần xác định vấn đề ở đâu để chọn việc tiếp theo có ích.

### 3.2. Ba nhãn tri thức đơn giản

Đề xuất gắn mỗi phát biểu một trạng thái:

1. **Đã có căn cứ trong phạm vi:** kèm nguồn, phiên bản, thời điểm hoặc người xác nhận.
2. **Giả thuyết/giả định:** điều nhóm dự đoán nhưng chưa được chứng minh đủ.
3. **Chưa rõ hoặc mâu thuẫn:** cần dữ liệu, quyết định hoặc người có thẩm quyền làm rõ.

Ví dụ:

| Phát biểu giả lập | Nhãn phù hợp | Việc tiếp theo |
|---|---|---|
| Đúng 20 triệu thuộc giám đốc theo dữ kiện bài | đã có căn cứ của tình huống | đưa vào mô hình và ca chuẩn |
| Đổi thông báo sẽ giúp người nộp bổ sung đúng hơn | giả thuyết | thử nhiệm vụ, xác định hành vi cần quan sát |
| `hasAttachment=true` nghĩa là đủ chứng từ | chưa có căn cứ | hỏi nguồn/đối chiếu dữ liệu, chưa dùng thay `FULL` |
| Không có mốc bắt đầu nghĩa là vẫn đang chờ | chưa có căn cứ nếu trạng thái cũng thiếu | xác minh trạng thái và đường ghi log |

Một ý kiến lặp lại nhiều lần không tự chuyển thành sự thật. Một quyết định lựa chọn phương án cũng không tự chứng minh kết quả sẽ đạt; cần giữ phần giả định còn lại để đo sau.

## 4. Ví dụ xuyên suốt: học và xây luồng phiếu

### 4.1. Dữ kiện đã cho

Thứ tự bắt buộc của dữ liệu giả lập:

1. Kiểm tra số tiền là số nguyên dương trước tiên.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đơn vị trong bài là đồng. Đúng 20 triệu thuộc giám đốc. Tiền có phần lẻ không được làm tròn để biến thành số nguyên hợp lệ. Chọn cấp chưa đồng nghĩa với phê duyệt xong, chỉ định một cá nhân cụ thể hoặc thanh toán.

Tóm tắt khái niệm, không phải mã thực thi:

```text
nếu tiền không phải số nguyên dương:
    trả kết quả tiền không hợp lệ; chưa chọn cấp
ngược lại nếu thiếu chứng từ:
    trả bổ sung; chưa chọn cấp
ngược lại nếu đã xác minh đủ chứng từ:
    dưới 20000000 → trưởng bộ phận
    từ 20000000 → giám đốc
ngược lại:
    xử lý trạng thái chưa rõ theo quy tắc được xác nhận; chưa chọn mặc định
```

Nhánh chưa rõ là **đề xuất cần xác nhận**, vì dữ kiện ban đầu chỉ nêu thiếu và đủ. Ví dụ có thể giữ để xác minh, chưa chọn cấp. Không tự biến `null`, lỗi nguồn hoặc trạng thái chưa kiểm tra thành thiếu/đủ mà không có hợp đồng.

### 4.2. Những điều vẫn cần discovery

Có quy tắc ngưỡng chưa có nghĩa đã đủ mọi chi tiết để vận hành. Cần làm rõ trong phạm vi triển khai:

- trường tiền nhận dạng số hay chuỗi, đơn vị và cách báo lỗi theo hợp đồng;
- ai xác minh chứng từ, danh mục nào áp dụng và dấu vết xác minh;
- trạng thái “đủ” có được thu hồi khi hồ sơ thay đổi không;
- gửi bổ sung giữ mã gì, có liên kết với lần nộp trước không;
- vai trò cấp duyệt ánh xạ sang ai trong từng đơn vị;
- kênh nào nhận phiếu và điểm nào chịu trách nhiệm chặn đầu vào;
- hàng đợi bắt đầu khi nào, “bắt đầu xử lý” là hành động gì;
- dữ liệu nào đủ để phân biệt sai cấp, đổi cấp do dữ kiện thay đổi và log thiếu;
- xử lý hồ sơ đang mở nếu cần sửa phiên bản ra sao.

Các câu hỏi này không cho phép thay ngưỡng 20 triệu hoặc bỏ thứ tự đã cho. Phỏng vấn người dùng có thể chỉ ra khó khăn với một quy tắc; thay đổi quy tắc cần nguồn và quyền tương ứng, không suy từ mức thích một giao diện.

### 4.3. Chọn lát công việc có kết quả

Một lát đề xuất cho phạm vi nhỏ: một loại phiếu, một đơn vị, một kênh; người nộp nhận đúng kết quả, có đường bổ sung, phiếu đủ điều kiện đến đúng cấp và có mốc đo tối thiểu. Có thể dùng người xác minh chứng từ nếu vai trò, công suất và ghi vết phù hợp.

Không đưa một lát “chọn cấp trước, bổ sung kiểm tra tiền/chứng từ ở sprint sau” vào dùng thật. Có thể chia task kỹ thuật để xây dần trong môi trường phát triển, nhưng hành trình được sử dụng phải đáp ứng điều kiện bắt buộc của phạm vi nhận.

BPMN có thể giúp nhóm cùng nhìn đường đi, người nhận việc và bổ sung; bảng quyết định/DMN giúp làm rõ điều kiện và kết quả. Chúng là mô hình để trao đổi và kiểm tra, chưa tự chứng minh tích hợp thực thi đúng. Nhóm cần liên kết mô hình với dữ kiện, ca và hành động thực tế.

## 5. Một vòng học–xây có phản hồi hai chiều

Sơ đồ dưới là khái niệm tổ chức công việc, không phải BPMN thực thi:

```mermaid
flowchart LR
    A[Nhu cầu và kết quả cần đạt] --> B[Khoảng trống và giả thuyết]
    B --> C[Thu bằng chứng phù hợp]
    C --> D[Quyết định và cập nhật hiểu biết]
    D --> E[Lát giải pháp và ví dụ dùng chung]
    E --> F[Xây và kiểm tra xuyên luồng]
    F --> G[Sử dụng trong phạm vi và đo]
    F --> B
    G --> B
    D --> H[Thử thêm, đổi hoặc không xây]
```

### 5.1. Trước khi xây: hỏi điều có thể đổi quyết định

Không cần khảo sát mọi chi tiết tương lai. Ưu tiên câu hỏi mà nếu hiểu sai sẽ làm mất kết quả, tạo hành vi sai hoặc gây sửa lại đáng kể. Trong luồng phiếu, ý nghĩa “đủ chứng từ” và khả năng giữ cấp lần đầu có thể quan trọng hơn màu biểu đồ chưa nằm trong phạm vi.

Một câu hỏi tốt gắn với lựa chọn cụ thể:

> “Trường nào chứng minh đã xác minh đủ chứng từ, ai chịu trách nhiệm và có thể quan sát nó qua kênh đã chọn không? Nếu chưa có, phương án có người xác minh có thực hiện được trong phạm vi này không?”

Câu “người dùng thích hệ thống tự động không?” chưa đủ để quyết định nguồn dữ kiện hay cách vận hành.

### 5.2. Trong khi xây: phát hiện mới trở thành việc chung

Giả lập kỹ sư thấy API chỉ trả `hasAttachment`, trong khi đặc tả dùng `FULL`. Cách xử lý đề xuất:

1. Ghi phát hiện, dữ liệu và phần luồng bị ảnh hưởng.
2. Cùng bên nghiệp vụ/nguồn làm rõ ý nghĩa và trạng thái chưa kiểm tra.
3. Xem lựa chọn: nguồn bổ sung dữ kiện, có người xác minh, đổi phạm vi kênh hoặc phương án khác phù hợp.
4. Ghi quyết định, giả định còn lại và tác động tới model, hợp đồng, story, ca và vận hành.
5. Kiểm tra dữ liệu qua luồng thực tế thuộc phạm vi trước sử dụng.

Không tự đổi `hasAttachment=true` thành `FULL` để giữ lịch. Cũng không cần dừng mọi công việc không liên quan nếu đã xác định được ranh giới. Nhóm có thể tiếp tục phần độc lập, trong khi phần phụ thuộc chưa được đưa vào sử dụng.

### 5.3. Sau khi dùng: kết quả thực quay lại câu hỏi ban đầu

Nếu người dùng vẫn cần người hỗ trợ giải thích thông báo, đó là dữ kiện cho câu hỏi dễ hiểu. Nếu cấp đúng nhưng chờ tăng, cần xem hàng đợi, nhân sự, lưu lượng và phép đo; chưa thể kết luận bảng quyết định làm chậm. Nếu log thiếu, cần sửa khả năng quan sát trước khi khẳng định kết quả toàn tập.

Một vòng chỉ khép lại khi biết bằng chứng dẫn tới quyết định gì. Thu phản hồi rồi lưu vào một thư mục không liên kết với backlog chưa giúp nhóm điều chỉnh công việc.
## 6. Chọn bằng chứng đúng với câu hỏi

### 6.1. Không dùng một loại bằng chứng cho mọi kết luận

| Điều cần biết | Cách thu bằng chứng đề xuất | Giới hạn phải ghi |
|---|---|---|
| Quy tắc ngưỡng/chứng từ là gì | nguồn quy tắc, tình huống cụ thể và người có trách nhiệm xác nhận | mức thích của người dùng không tự sửa chính sách |
| Người dùng hiểu thông báo không | quan sát nhiệm vụ với prototype và dữ liệu phù hợp | chưa chứng minh backend hoặc công việc thật hoạt động |
| Nguồn có dữ kiện cần thiết không | hợp đồng, mẫu dữ liệu, trao đổi với bên cung cấp và thử tích hợp | vài mẫu không phủ mọi lỗi/phiên bản |
| Hệ thống áp dụng đúng điều kiện không | ca chuẩn có căn cứ độc lập, kết quả và tác vụ xuyên luồng | kiểm tra một hàm chưa chứng minh mọi kênh |
| Giải pháp có dùng được trong công việc không | thử trong phạm vi phù hợp, ghi hành vi, ngoại lệ và hỗ trợ | nhóm nhỏ có hỗ trợ chưa đại diện toàn tổ chức |
| Kết quả có cải thiện không | đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và dữ liệu đủ | thay nhân sự, lưu lượng hoặc cơ cấu phiếu có thể ảnh hưởng |

Một prototype trông hợp lý chưa chứng minh đúng cấp tại biên 20 triệu. Ngược lại, bộ ca ngưỡng đều đúng chưa cho biết người nộp hiểu cách bổ sung. Có thể cần nhiều loại bằng chứng cho cùng một lát.

### 6.2. Thẻ câu hỏi/giả thuyết

Mẫu đề xuất:

```text
questionId:
Kết quả hoặc quyết định cần hỗ trợ:
Điều đã có căn cứ và nguồn:
Điều chưa rõ / giả thuyết:
Hệ quả nếu hiểu sai:
Nhóm người, loại phiếu, kênh và giới hạn:
Cách học nhỏ nhất phù hợp:
Bằng chứng cần thu, cách nhận diện và giới hạn:
Cách diễn giải: tiếp tục / sửa / chưa rõ / bỏ hướng:
Người tham gia và người xác nhận theo phạm vi:
Quyết định, hành động và liên kết bị ảnh hưởng:
```

Ví dụ giả lập `Q-DOC-01`:

- Quyết định: có thể dùng nguồn hiện tại để biểu diễn đủ chứng từ cho lát biểu mẫu/API đã chọn không.
- Đã biết: tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước cấp.
- Chưa rõ: trường có tệp có kèm xác minh hay không; ai cập nhật kết quả xác minh.
- Cách học: cùng nghiệp vụ và bên nguồn lần theo hồ sơ mẫu đủ, thiếu, có tệp nhưng chưa kiểm tra; kiểm tra hợp đồng và dấu vết.
- Bằng chứng cần: nghĩa của trạng thái, người chịu trách nhiệm, thời điểm/phiên bản, hành vi khi thiếu hoặc lỗi nguồn.
- Quyết định có thể: dùng dữ kiện đã được chứng minh; thêm bước người xác minh có trách nhiệm; bổ sung nguồn; hoặc thu hẹp kênh nếu chưa có đường đúng.

Kết quả “chưa đủ bằng chứng” vẫn hữu ích nếu chỉ rõ thiếu gì và việc cần làm tiếp. Không đổi nhãn thành “đã xác nhận” chỉ vì sắp tới giờ lập kế hoạch.

### 6.3. Ví dụ thử khả năng hiểu, không phải chứng minh quy tắc

Giả lập nhóm thử thông báo bổ sung mới với sáu người trên prototype: bốn người tự xác định được giấy tờ cần bổ sung; hai người cần giải thích. Các số này chỉ để luyện cách diễn giải, không là kết quả nghiên cứu thật hay chuẩn cỡ mẫu.

Cách ghi phù hợp:

> “Trong sáu người và nhiệm vụ đã thử, có hai người cần trợ giúp. Cần xem lại chỗ gây hiểu sai, sửa và kiểm tra tiếp. Kết quả chưa chứng minh mọi nhóm tự thực hiện được, chưa kiểm tra việc backend trả bổ sung trước chọn cấp.”

Không dùng kết quả đó để nói “hệ thống tuân thủ 100% quy tắc” hoặc “chờ đã giảm”. Cần tách quan sát, cách giải thích và quyết định. Nếu người điều phối gợi ý, ghi rõ mức hỗ trợ thay vì tính như tự hoàn thành.

## 7. Giữ một mạch hiểu biết từ nhu cầu tới kết quả

### 7.1. Bộ liên kết tối thiểu

BA có thể giữ các thành phần sau trong công cụ hiện có; không bắt buộc tạo một tài liệu riêng cho mỗi thành phần:

1. Vấn đề, người chịu tác động và kết quả cần đạt.
2. Câu hỏi, giả định, bằng chứng và giới hạn.
3. Quyết định, nguồn/quyền xác nhận và phần còn mở.
4. Mô hình quy trình/quy tắc, dữ liệu và ví dụ dùng chung.
5. Lát backlog, tiêu chí chấp nhận, ca và kết quả kiểm tra.
6. Phiên bản, phạm vi sử dụng, log và kết quả quan sát.
7. Hành động tiếp theo và người nhận trách nhiệm.

Mục tiêu là truy được vì sao đang xây điều này, điều kiện nào áp dụng và kết quả nào đã được chứng minh. Có thể dùng mã ngắn và liên kết thay vì sao chép quy tắc vào nhiều chỗ rồi để chúng lệch nhau.

### 7.2. Bảng liên kết ví dụ

Các mã dưới đây được đặt **giả lập** cho bài học:

| Nguồn/câu hỏi | Quyết định/hiểu biết | Tác động tới delivery | Bằng chứng cần thu |
|---|---|---|---|
| `R-MONEY`: tiền nguyên dương trước tiên | không đánh giá chứng từ/cấp để bỏ qua tiền sai | hợp đồng tiền, phản hồi lỗi, thứ tự luồng | tiền 0, âm, lẻ, thiếu; không có cấp/tác vụ duyệt |
| `Q-DOC-01`: có tệp khác đã xác minh | chỉ dùng trạng thái đủ có nghĩa đã được xác nhận | nguồn trạng thái, bước xác minh, bổ sung, nhánh chưa rõ | đủ/thiếu/chưa kiểm tra và lỗi nguồn xuyên kênh |
| `R-LEVEL`: biên 20 triệu | dưới thuộc trưởng bộ phận; từ thuộc giám đốc | bảng quyết định, ánh xạ vai trò và tác vụ | 19999999, 20000000, 20000001 với chứng từ đủ |
| `Q-MEASURE`: đo chờ và cấp lần đầu | thống nhất mốc, tập đo và cách báo thiếu log | sự kiện hàng đợi/bắt đầu, lịch sử và báo cáo | đối soát phiếu với mốc, cấp thực và trạng thái mở |
| `H-MESSAGE`: thông báo dễ hiểu hơn | chưa kết luận trước khi quan sát | thiết kế thông báo, hướng dẫn và thử nhiệm vụ | thao tác, hỗ trợ, lỗi hiểu và giới hạn mẫu |

Bảng không ghi các thử đã PASS; nó cho biết cần gì để làm rõ và xác minh. Khi có bằng chứng thật, lưu đúng phiên bản và kết quả, không chỉ đổi màu ô.

### 7.3. Cùng đọc các ví dụ trước và trong khi xây

Một cuộc trao đổi ngắn có nghiệp vụ, BA, người xây và người kiểm tra có thể dùng các ca dưới đây. Mọi đầu ra phải được kiểm tra cùng hành động phát sinh, không chỉ nhãn trên màn hình.

| Dữ liệu phiếu | Kết quả chuẩn theo tình huống/đề xuất |
|---|---|
| `0`, chứng từ đủ | tiền không hợp lệ, chưa chọn cấp |
| `-100`, thiếu chứng từ | tiền không hợp lệ trước, chưa chọn cấp |
| `12500000.50`, chứng từ đủ | tiền không nguyên đồng, không làm tròn, chưa chọn cấp |
| thiếu giá trị tiền | xử lý thiếu tiền theo hợp đồng, chưa chọn cấp |
| `12000000`, thiếu chứng từ | trả bổ sung, cấp rỗng |
| `20000000`, thiếu chứng từ | trả bổ sung, chưa chọn giám đốc |
| `19999999`, đã xác minh đủ | trưởng bộ phận |
| `20000000`, đã xác minh đủ | giám đốc |
| `20000001`, đã xác minh đủ | giám đốc |
| `12000000`, chưa rõ chứng từ | theo đề xuất giữ để xác minh, chưa chọn cấp; cần xác nhận cách xử lý |

Khi có tệp nhưng chưa kiểm tra, hỏi “đây thuộc trạng thái nào, dựa vào đâu?” thay vì đoán từ tên trường. Nếu các bên trả lời khác nhau, vừa phát hiện một khoảng cách cần giải quyết trước khi dựa vào dữ kiện đó.

Chuẩn mong đợi cần có căn cứ độc lập. Không lấy kết quả chương trình hiện tại điền lại thành expected chỉ để mọi ca xanh.

### 7.4. Tiêu chí chấp nhận, chất lượng và hiểu biết còn mở

Một story đề xuất có thể viết:

> “Với loại phiếu trong phạm vi đã xác nhận, người nộp nhận kết quả tiếp nhận rõ; tiền sai không được chọn cấp, tiền hợp lệ thiếu chứng từ được trả bổ sung, phiếu đủ điều kiện đến đúng cấp và có dấu vết phục vụ đo.”

Tiêu chí chấp nhận cụ thể hóa hành vi của lát đó. Bên cạnh ca tiền/chứng từ/ngưỡng, cần xem gửi lại, nguồn lỗi, tác vụ, mốc và quyền theo phạm vi thực. Các tiêu chí không tự thay mọi điều kiện chất lượng chung.

Trong Scrum Guide 2020, refinement là hoạt động liên tục làm rõ và chia nhỏ Product Backlog; Increment phải dùng được và đáp ứng Definition of Done. Nếu cần một bảng kiểm “đủ rõ để chọn”, nhóm có thể thỏa thuận theo bối cảnh; không gọi nó là một Definition of Ready bắt buộc do Scrum quy định. Tiêu chí chấp nhận của một item và Definition of Done có mục đích khác nhau. Xem [Scrum Guide 2020](https://scrumguides.org/scrum-guide.html).

“Đã có prototype”, “BA đã ký” hoặc “đã phát triển xong” chưa tự chứng minh các điều kiện đó. Discovery cũng không tạo bảo đảm mọi bất định đã hết. Ghi phần còn mở cùng cách theo dõi và giới hạn sử dụng phù hợp.

## 8. Tổ chức cộng tác mà không tạo một dây chuyền bàn giao

### 8.1. Nhịp làm việc đề xuất

Có thể phối hợp ba khoảng nhìn cùng lúc:

| Khoảng nhìn | Hoạt động đề xuất | Điểm nối với các phần khác |
|---|---|---|
| Việc đang dùng/đã giao | đọc dữ liệu, vấn đề, hỗ trợ và kết quả | tạo câu hỏi hoặc công việc sửa có căn cứ |
| Lát đang xây | làm rõ chi tiết, kiểm tra tích hợp và ví dụ | đưa phát hiện mới về câu hỏi/quyết định; cập nhật ca |
| Lựa chọn sắp cần | học bất định có thể đổi quyết định đầu tư/phạm vi | giúp nhóm chọn việc phù hợp thay vì chuẩn bị vô hạn |

Không cần mọi thành viên dự mọi buổi. Cần người xây/kiểm tra tham gia đủ sớm vào câu hỏi ảnh hưởng khả thi và bằng chứng, người làm discovery theo được kết quả thực thi, người vận hành có tiếng nói trước sử dụng. BA giúp nối các bên, không trở thành người duy nhất được biết lý do.

Không đặt định mức như “discovery phải trước delivery hai sprint” cho mọi công việc. Tùy mức bất định, phụ thuộc và năng lực, nhóm chọn mức tìm hiểu đủ để ra quyết định kế tiếp, rồi xem lại khi có dữ kiện mới.

### 8.2. Trách nhiệm theo vai trò

| Vai trò đề xuất | Phần đóng góp |
|---|---|
| Người dùng/người trực tiếp làm việc | tình huống, khó khăn, hành vi và phản hồi sử dụng |
| Chủ sở hữu nghiệp vụ | nguồn quy tắc, ý nghĩa dữ liệu/kết quả và quyết định trong quyền |
| Người phụ trách sản phẩm/ưu tiên | kết quả mục tiêu, lựa chọn và thứ tự đầu tư theo trách nhiệm được giao |
| BA | làm rõ vấn đề, mô hình, giả định, ví dụ, liên kết và tác động thay đổi |
| Thiết kế | cách tương tác, thông tin, prototype và bằng chứng sử dụng |
| Kỹ thuật và kiểm thử | khả thi, hợp đồng, thực thi, ca, chất lượng và quan sát |
| Vận hành/dữ liệu/bên nguồn | trách nhiệm thực tế, trạng thái, mốc, đối soát và khả năng hỗ trợ |

Đây là phân công đề xuất, không phải vai trò bắt buộc giống nhau ở mọi tổ chức. Một người có thể giữ nhiều phần. Quyền đổi quy tắc hoặc triển khai cần căn cứ riêng; không suy từ việc người đó chủ trì một buổi discovery.

### 8.3. Khi phát hiện mới trong công việc đang thực hiện

Trước hết phân loại để xử lý đúng:

- **Chi tiết chưa rõ:** ví dụ một trường có nghĩa nào, cần bổ sung bằng chứng/diễn đạt.
- **Lỗi so với chuẩn đã rõ:** ví dụ đủ chứng từ đúng 20 triệu bị đưa trưởng bộ phận; cần xử lý lỗi và phần bị ảnh hưởng.
- **Đề nghị đổi nhu cầu/quy tắc:** ví dụ muốn đổi ngưỡng; cần nguồn và quyết định có quyền.
- **Bất định về kết quả:** ví dụ người dùng vẫn cần trợ giúp; cần phân tích và thử lựa chọn tiếp.

Không gọi mọi thứ là “yêu cầu thay đổi” để đẩy lỗi đã rõ sang sau. Cũng không coi mọi ý tưởng mới là lỗi của bản đang xây. Ghi dữ kiện, chuẩn áp dụng và tác động trước khi quyết định.

Nếu dùng Scrum, phạm vi có thể được làm rõ và thương lượng với Product Owner khi học thêm, trong khi giữ Sprint Goal và chất lượng; không dùng phát hiện mới làm cớ tự thêm việc vô hạn hoặc giảm chất lượng. Căn cứ là [Scrum Guide 2020 — The Sprint](https://scrumguides.org/scrum-guide.html#the-sprint).

Một cơ chế xử lý chung đề xuất:

```text
Phát hiện → giữ bằng chứng → xác định phần ảnh hưởng và chuẩn
→ cùng người liên quan xem lựa chọn/phụ thuộc
→ quyết định trong quyền → cập nhật các liên kết bị ảnh hưởng
→ kiểm tra lại → quan sát kết quả
```

Nếu dữ kiện chứng từ chưa rõ, phần phụ thuộc vào nó chưa được chọn cấp mặc định. Nhóm có thể làm tiếp phần độc lập hoặc thu hẹp phạm vi có trách nhiệm. Nếu lỗi đã tạo tác vụ, sửa mã chưa đủ: cần đối soát công việc đã phát sinh và cách điều chỉnh được người có trách nhiệm quyết định.

## 9. Đo xem việc kết hợp có tạo hiểu biết và kết quả không

### 9.1. Chọn số đo liên quan đến quyết định

Các quan sát đề xuất gồm:

- câu hỏi quan trọng nào đã có bằng chứng đủ cho quyết định, câu nào còn treo và vì sao;
- thời gian từ khi nêu câu hỏi tới khi có quyết định có căn cứ, với mốc thống nhất;
- trường hợp phải sửa vì hiểu khác nhau, loại nguyên nhân và phần ảnh hưởng;
- phát hiện từ người xây/kiểm tra/vận hành đã đổi phương án hoặc tránh công việc nào;
- kết quả sử dụng, lỗi, hỗ trợ, chờ và chất lượng log của lát đã giao.

Không đặt mục tiêu giảm mọi câu hỏi: nhóm bắt đầu làm việc minh bạch có thể ghi nhiều câu hỏi hơn. Không coi mọi lần sửa prototype là lãng phí; đó có thể là học sớm có ích. Số tài liệu, buổi họp hoặc story hoàn thành chưa chứng minh khoảng cách hiểu biết đã giảm.

Khi ghi “sửa do hiểu khác”, cần mô tả căn cứ và hệ quả, tránh dùng số đó để phạt người nêu vấn đề. Nếu phát hiện bị giấu, báo cáo đẹp hơn nhưng khả năng học kém đi.

### 9.2. Chờ và tuổi hàng đợi còn mở

Định nghĩa đề xuất cho phiếu đủ điều kiện:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Thời điểm vào hàng đợi cấp duyệt nằm sau kiểm tra tiền và chứng từ đạt. Nếu cần đo chờ bổ sung/tiếp nhận, đặt đại lượng riêng với mốc rõ. Kết thúc phê duyệt không tự là bắt đầu xử lý.

Ví dụ giả lập độc lập, cùng ngày/múi giờ: W1 vào 08:00, bắt đầu 08:30, nên chờ đã kết thúc 30 phút. W2 vào 08:10, được xác nhận đang chờ tại 11:00, nên tuổi mở 170 phút; chờ đã kết thúc chưa có.

Không điền W2 bằng 0 trong trung bình chờ đã kết thúc hoặc trộn 170 với 30 như hai giá trị cùng loại. Thiếu mốc bắt đầu chưa chứng minh còn chờ nếu trạng thái cũng chưa rõ. Báo số đã bắt đầu, còn mở đã xác nhận, chưa rõ và phạm vi thời gian đi cùng số đo.

### 9.3. Sai cấp lần đầu và độ bao phủ log

Định nghĩa đề xuất:

```text
Sai cấp lần đầu = số phiếu tiền hợp lệ, đủ chứng từ chọn sai cấp lần đầu
                 / số phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu
```

Nếu đủ dữ liệu mới tính tỷ lệ cho toàn tập. Phiếu sai tiền hoặc thiếu chứng từ vẫn bị chọn cấp là vi phạm tiếp nhận riêng, không được giấu vì nằm ngoài mẫu số đủ điều kiện. Sửa cấp sau không xóa lần sai đầu.

Ví dụ **hoàn toàn giả lập** gồm 80 phiếu duy nhất ở lần tiếp nhận đang xét:

| Nhóm | Số phiếu | Dữ liệu giả lập |
|---|---:|---|
| Sai tiền | 8 | bị chặn, chưa có cấp |
| Tiền hợp lệ thiếu chứng từ | 12 | trả bổ sung, chưa có cấp |
| Hợp lệ đủ chứng từ | 60 | 58 có log cấp lần đầu, 2 thiếu log |
| Trong 58 phiếu đủ log | — | 56 đúng cấp, 2 sai cấp |

Tỷ lệ sai cấp **quan sát được** là `2/58 × 100% ≈ 3.45%`. Độ bao phủ log là `58/60 × 100% ≈ 96.67%`. Chưa đủ căn cứ báo tỷ lệ sai cấp của cả 60 phiếu; không lấy `2/60` như thể hai phiếu thiếu log đều đúng. Không lấy tổng 80 làm mẫu số này. Nếu mẫu số không có phần tử, ghi chưa có dữ liệu phù hợp thay vì 0%.

Hai ca sai dẫn tới câu hỏi về nguyên nhân, phiên bản, nguồn và tác động; hai log thiếu dẫn tới câu hỏi về khả năng quan sát và đối soát. Cần xác minh trước quyết định dựa trên tỷ lệ toàn tập. Một mô hình riêng lẻ đúng không giải quyết được việc toàn luồng tạo kết quả sai.

### 9.4. Không gán mọi thay đổi kết quả cho cách làm mới

Muốn nói kết hợp discovery–delivery làm giảm chờ hoặc sai, cần dữ liệu trước/sau hoặc đối chứng phù hợp, định nghĩa nhất quán và xem các yếu tố thay đổi khác. Nhân sự tăng, loại phiếu dễ hơn, lưu lượng giảm hoặc hỗ trợ sát hơn đều có thể ảnh hưởng.

Trước khi có bằng chứng đó, có thể báo điều đã quan sát trong phạm vi và các giả thuyết nguyên nhân, chưa khẳng định quan hệ nhân quả. Mục tiêu của số đo là chọn việc tiếp theo có căn cứ, không chứng minh một tên phương pháp luôn hiệu quả.
## 10. Đặt đúng câu hỏi trong các tình huống độc lập

Các ca dưới đây độc lập với nhau và với số liệu phiếu ở mục 9. Các mã, lựa chọn thiết kế và bước thu bằng chứng bổ sung là giả lập/đề xuất. Không gộp dữ liệu CRM với hồ sơ nhà cung cấp hoặc cộng các số liệu thành một kết quả chung.

### 10.1. Hoàn tiền: phân biệt ý định nghiệp vụ và lần gửi

Dữ kiện: đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000` đồng; yêu cầu thứ hai gửi trùng. Kết quả mong đợi của hai lần hoàn hợp lệ là đã hoàn `500000`, còn lại `400000` đồng. Lần gửi lại của yêu cầu thứ hai không tạo một ý định hoàn mới.

Discovery cần làm rõ cách nhận diện cùng yêu cầu, trạng thái khi chưa biết kết quả và trách nhiệm đối soát. “Cùng số tiền” chưa đủ để chứng minh cùng một yêu cầu; có thể có các lần hoàn độc lập bằng nhau. Đề xuất cơ chế khóa gắn với ý định, với phạm vi/thời gian lưu và xử lý cùng khóa khác nội dung được xác nhận.

Delivery cần chứng minh lần gửi đầu, gửi lại và lỗi phản hồi không tạo hoàn thêm ngoài ý định, đồng thời giữ dấu vết kết quả. Nếu đồng thời thuộc phạm vi, cần xem cả cạnh tranh giữa các lần xử lý. Một thiết kế được đồng ý trên bảng chưa chứng minh việc ghi nhận và thực thi chống trùng.

Nếu quan sát tổng đã hoàn `700000`, đó là dấu hiệu phải đối soát xem có thực thi lặp hoặc một dữ kiện khác chưa biết; không tự sửa con số báo cáo thành `500000`. Ví dụ là phân tích học tập, không phải hành động hoàn tiền thật.

### 10.2. Fit-Gap: hai phương án CRM

Dữ kiện: so sánh **hai phương án CRM**. Có thể đặt tên giả lập `CRM-A` và `CRM-B`. Discovery làm rõ cùng tập nhu cầu, nghĩa của đáp ứng, khoảng trống chấp nhận được và quyết định cần hỗ trợ. Chưa có bằng chứng thì giữ nhãn chưa rõ.

Một lát kiểm chứng đề xuất có thể dùng một hành trình đại diện cho câu hỏi đang xét, cùng dữ liệu và tiêu chí cho cả hai phương án. Phần triển khai/thử tích hợp giúp kiểm tra tuyên bố đáp ứng thay vì chỉ dựa vào slide. Kết quả của một hành trình không tự chứng minh mọi nghiệp vụ CRM.

Không có dữ liệu đáp ứng/chi phí thì chưa chọn phương án thắng. Có thể kết luận cần bằng chứng nào tiếp theo. Hai phương án này không phải ba hồ sơ nhà cung cấp của ca sau.

### 10.3. Nhà cung cấp: ba hồ sơ riêng, lọc trước điểm

Dữ kiện: có **ba hồ sơ độc lập với Fit-Gap**, loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Giả lập `NCC-1` và `NCC-3` đã chứng minh đạt tập điều kiện bắt buộc; `NCC-2` chưa chứng minh một điều kiện.

Discovery cần xác nhận điều kiện, loại bằng chứng, cách xét và trách nhiệm. Với ràng buộc bài, `NCC-2` bị loại khỏi tập chấm tại lần xét này. Không dùng giá tốt hoặc điểm tổng cao để bù, cũng không cho 0 ở tiêu chí bắt buộc rồi tiếp tục xếp hạng cả ba.

Delivery của một công cụ/quy trình hỗ trợ cần giữ riêng kết quả đủ điều kiện, lý do/bằng chứng, tập được chấm và phép tính điểm. Ca “chưa chứng minh” phải kiểm tra trước bước chấm. Nếu có cơ chế bổ sung/xét lại được cho phép, giữ lần xét và lý do thay đổi, không viết đè lịch sử.

Bài chưa cung cấp điểm/trọng số nên chưa xếp `NCC-1` và `NCC-3`. Trạng thái chưa chứng minh ở một lần xét cũng không chứng minh nhà cung cấp đó mãi mãi không thể đáp ứng.

### 10.4. API giao hàng: tách thời điểm nhận và thứ tự nghiệp vụ

Dữ kiện: sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Ví dụ giả lập: nguồn xác nhận thứ tự nghiệp vụ của `WB001` là `E1 → E2 → E3`, nhưng đích nhận:

```text
(WB001, E1), (WB001, E3), (WB001, E3), (WB001, E2)
```

Có bốn lần nhận, ba khóa sự kiện duy nhất theo cặp `(mã vận đơn, mã sự kiện)`. `E3` lặp; `E2` đến muộn. Nguồn thứ tự đã được giả định rõ; không suy thứ tự nghiệp vụ từ tên mã hoặc thứ tự mạng nhận.

Discovery cần làm rõ ý nghĩa sự kiện, hợp đồng mã, căn cứ thứ tự, tập kỳ vọng, thời hạn đối soát và trách nhiệm khi thiếu/xung đột. Delivery cần kiểm tra lưu vết nhận, nhận diện trùng, áp dụng trạng thái và đối soát. Giữ bốn lần nhận để điều tra có thể đi cùng việc chỉ áp dụng một tác động cho cùng sự kiện theo thiết kế được xác nhận.

Cùng khóa khác nội dung cần cách xử lý xung đột, không tự chọn bản sau. Sự kiện cũ đến muộn không tự được dùng để làm lùi trạng thái hiện tại; cách áp dụng phải theo ngữ nghĩa được xác nhận và vẫn xét thông tin cần cho lịch sử.

Tại thời điểm mới nhận `E1, E3, E3`, chưa thấy `E2` chưa đủ gọi thất lạc: có thể đang trễ. Cần nguồn kỳ vọng và thời hạn đã thỏa thuận để nghi thiếu và đối soát. Một bản nhận có mã sự kiện rỗng là lỗi dữ liệu khác với một sự kiện không đến. Sau khi nhận cả chuỗi ví dụ, `E2` đã có trong tập kỳ vọng.

## 11. Bài tập thực hành

Làm trước khi đọc phần tự đối chiếu ở mục 12. Các cấu hình và số liệu bổ sung đều giả lập. Các bài tập là những góc thực hành trong cùng chủ đề kết hợp discovery–delivery.

### Bài 1 — Tách điều đã biết, giả thuyết và chưa rõ

Trong một cuộc trao đổi giả lập, nhóm ghi:

1. Tiền phải là số nguyên dương trước khi xét chứng từ.
2. Có tệp tải lên thì đủ chứng từ.
3. Đúng 20 triệu thuộc trưởng bộ phận.
4. Thông báo mới sẽ giúp mọi người tự bổ sung được.
5. Không có mốc bắt đầu xử lý thì thời gian chờ bằng 0.
6. Kiểm tra bảng chọn cấp trên giao diện chứng minh API cũng đúng.

Với từng phát biểu, xác định trạng thái tri thức và căn cứ từ tình huống. Viết một câu hỏi hoặc một ca kiểm tra phù hợp cho phần còn thiếu/sai. Phân biệt chỗ cần người sở hữu quy tắc xác nhận với chỗ cần quan sát người dùng hoặc bằng chứng kỹ thuật.

### Bài 2 — Thiết kế thẻ câu hỏi và đường phản hồi

Giả lập API chỉ trả `hasAttachment`; nghiệp vụ yêu cầu đủ chứng từ nghĩa là đã xác minh danh mục. Nhóm đang xây biểu mẫu và API cho cùng loại phiếu. Một thành viên đề xuất coi `hasAttachment=true` là đủ trong bản đầu, đợi discovery sprint sau làm rõ.

Hãy:

1. Viết thẻ câu hỏi ngắn có quyết định, điều chưa rõ, hệ quả, cách thu bằng chứng và người cần tham gia.
2. Đề xuất hai lựa chọn hợp lệ nếu nguồn chưa có dữ kiện xác minh, cùng điều kiện của mỗi lựa chọn.
3. Nêu phần việc nào có thể tiếp tục độc lập và phần nào chưa được dùng theo giả định chưa có căn cứ.
4. Liệt kê các liên kết cần cập nhật sau quyết định và bằng chứng delivery cần thu.

Không tự đổi quy tắc thiếu chứng từ hoặc bỏ kênh mà không xét phạm vi và trách nhiệm xử lý ngoài kênh mới.

### Bài 3 — Một prototype đã đủ để kết luận gì?

Giả lập sáu người thử prototype thông báo bổ sung: bốn người tự làm đúng nhiệm vụ, hai người cần giải thích. Không có backend, chưa đo công việc thật và chưa thử API. Nhóm muốn ghi “đã xác nhận yêu cầu, được phép triển khai toàn bộ và chắc chắn giảm chờ”.

Hãy viết lại kết luận theo quan sát, giới hạn và quyết định tiếp theo. Nêu ít nhất ba loại bằng chứng còn cần cho luồng phiếu. Thiết kế một lát có ích mà vẫn giữ tiền → chứng từ → cấp và dữ liệu đo; không chia thành các bản dùng thật bỏ điều kiện.

### Bài 4 — Dùng số đo để chọn việc học/sửa tiếp

Tập giả lập có 80 phiếu duy nhất: 8 sai tiền bị chặn, 12 tiền hợp lệ thiếu chứng từ trả bổ sung, 60 hợp lệ đủ chứng từ. Trong 60 có 58 log cấp lần đầu: 56 đúng, 2 sai; hai phiếu thiếu log chưa xác định được cấp.

Ví dụ chờ độc lập, cùng ngày/múi giờ: W1 vào hàng đợi 08:00, bắt đầu 08:30. W2 vào 08:10 và được xác nhận đang chờ tại 11:00.

Hãy:

1. Tính tỷ lệ sai cấp quan sát được và độ bao phủ log, nêu tập đo.
2. Giải thích vì sao chưa báo tỷ lệ toàn bộ 60 và vì sao không chia lỗi này cho 80.
3. Tính hai đại lượng chờ phù hợp, giải thích cách báo W2.
4. Nêu câu hỏi discovery và công việc delivery có thể phát sinh, cùng bằng chứng để quyết định tiếp. Không tự đặt tỷ lệ sai được phép.

### Bài 5 — Chọn đúng bằng chứng cho bốn ca độc lập

| Ca | Dữ kiện | Việc cần làm |
|---|---|---|
| Hoàn tiền | đơn hàng 900000, hoàn 300000 và 200000 đồng, yêu cầu thứ hai gửi trùng | tính kết quả mong đợi; nêu câu hỏi nhận diện và bằng chứng thực thi |
| Fit-Gap | hai phương án CRM, chưa có dữ liệu đáp ứng | nêu việc phải học, một phép kiểm chứng nhỏ và giới hạn lựa chọn |
| Nhà cung cấp | ba hồ sơ riêng; giả lập hai đã chứng minh đủ, một chưa chứng minh | xác định tập chấm, câu hỏi về bằng chứng và ca kiểm tra thứ tự xử lý |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | đếm lần nhận/khóa duy nhất, phân biệt trùng/muộn và điều kiện nghi thất lạc |

Với từng ca, nêu một kết luận mà chỉ có tài liệu/prototype chưa đủ để đưa ra. Không ghép hai phương án CRM với ba hồ sơ nhà cung cấp.

## 12. Tự đối chiếu

### Bài 1

1. **Tiền nguyên dương trước:** có căn cứ trong dữ kiện bài. Cần chuyển thành hợp đồng và ca 0, âm, lẻ, thiếu; kiểm tra chưa tạo cấp/tác vụ duyệt.
2. **Có tệp nghĩa là đủ:** chưa có căn cứ. Cần nghiệp vụ/bên nguồn xác nhận nghĩa, danh mục, người xác minh và dấu vết; xem ca có tệp nhưng chưa kiểm tra.
3. **Đúng 20 triệu thuộc trưởng bộ phận:** mâu thuẫn dữ kiện. Chuẩn là giám đốc khi hợp lệ và đủ chứng từ; thêm ca đúng ngưỡng và kiểm tra đầu ra/tác vụ. Không phỏng vấn mức thích để quyết định lại ngưỡng.
4. **Thông báo giúp mọi người tự bổ sung:** giả thuyết, còn khái quát quá rộng. Xác định nhóm/nhiệm vụ và quan sát hành vi, hỗ trợ; không dùng làm bảo đảm cho mọi người.
5. **Thiếu mốc bằng 0:** không có căn cứ và làm sai cách đo. Cần phân biệt còn mở đã xác nhận với chưa rõ; xác minh trạng thái và cơ chế ghi mốc.
6. **Giao diện chứng minh API:** suy vượt bằng chứng. Cần kiểm tra đúng kênh API, thứ tự kiểm tra, dữ kiện, lỗi và hành động phát sinh trong phạm vi.

Các cách xử lý khác nhau vì loại câu hỏi khác nhau. Nguồn chính sách, nghĩa dữ kiện, khả năng sử dụng và thực thi không được chứng minh thay thế bằng cùng một buổi đồng ý tài liệu.

### Bài 2

Thẻ có thể mang câu hỏi “Dữ kiện nào cho phép kết luận đã xác minh đủ chứng từ qua API?”. Hệ quả nếu hiểu sai là chọn cấp sớm, tạo việc không đủ điều kiện. Cần nghiệp vụ, bên nguồn, BA, kỹ thuật/kiểm thử và người vận hành bước xác minh cùng xem hợp đồng, mẫu có tệp nhưng chưa đủ và dấu vết.

Hai lựa chọn đề xuất:

- Bổ sung/đổi nguồn để có trạng thái xác minh đủ nghĩa, có người chịu trách nhiệm, phiên bản và hành vi lỗi được xác nhận; kiểm tra xuyên luồng trước dùng.
- Dùng bước người xác minh có trách nhiệm và trạng thái ghi nhận rõ trong phạm vi phù hợp; xác nhận công suất, quyền, bàn giao và phép đo. Nếu thu hẹp kênh thay vì xử lý API mới, phải có quyết định phạm vi và luồng hiện hành có trách nhiệm cho hồ sơ liên quan.

Không phải mọi lựa chọn đều khả thi tại mọi tổ chức; cần bằng chứng tương ứng. `hasAttachment=true` không được tự nâng thành `FULL`.

Có thể tiếp tục việc độc lập như diễn đạt quy tắc tiền, ca ngưỡng hoặc thiết kế thông báo trong môi trường phù hợp, nếu không dựa vào giả định sai. Chưa cho phần phụ thuộc dữ kiện chưa rõ chọn cấp thật. Cập nhật từ vựng, mô hình, hợp đồng, story, ca chuẩn, nguồn trạng thái, vận hành và dữ liệu đo; kiểm tra đủ/thiếu/chưa rõ/lỗi qua chính kênh và cả tác vụ tạo/không tạo.

### Bài 3

Kết luận phù hợp: trong sáu người/nhiệm vụ trên prototype, bốn tự hoàn thành và hai cần giải thích; cần tìm chỗ hiểu sai, điều chỉnh và thử tiếp. Chưa chứng minh backend, API, vận hành toàn bộ hoặc giảm chờ. Ghi mức hỗ trợ và điều kiện thử, không coi sáu người là mẫu đại diện mặc định.

Bằng chứng còn cần có thể gồm:

- nguồn/quy tắc chứng từ và ý nghĩa trạng thái đủ;
- bộ ca tiền/chứng từ/ngưỡng có chuẩn độc lập;
- thực thi xuyên kênh với tác vụ, lỗi và gửi lại;
- người nhận việc, hỗ trợ và xử lý hồ sơ mở;
- mốc chờ/cấp lần đầu, log và dữ liệu sử dụng đủ cho phép đo.

Một lát đề xuất là một đơn vị/loại phiếu/kênh, có đầy đủ tiếp nhận, trả bổ sung, định tuyến đủ điều kiện, người xử lý và ghi vết. Dashboard nâng cao có thể để sau nếu báo cáo tối thiểu đã phục vụ đối soát; dữ liệu mốc cần thiết không được lùi theo dashboard.

### Bài 4

Sai cấp quan sát được: `2/58 × 100% ≈ 3.45%`. Bao phủ log: `58/60 × 100% ≈ 96.67%`. Hai phiếu chưa rõ không được coi là đúng. Nhóm 8/12 đã có kết quả tiếp nhận riêng; chúng không thuộc mẫu số phiếu đủ điều kiện của chỉ số sai cấp này. Nếu các nhóm đó vẫn bị chọn cấp, phải báo vi phạm riêng.

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chờ đã kết thúc chưa có. Không gán W2 bằng 0 hoặc đưa 170 vào cùng trung bình chờ đã kết thúc. Báo số ca và trạng thái để người đọc hiểu phạm vi.

Câu hỏi tiếp theo: hai ca sai có cùng nguyên nhân/phiên bản/kênh không; hai log thiếu do chưa ghi, thất lạc hay chưa truy được; cấp thực tế và tác vụ ở đâu; mốc chờ có đúng nghĩa không. Công việc delivery có thể là sửa thực thi/ghi log, bổ sung ca, đối soát tác vụ và kiểm tra phần bị ảnh hưởng sau quyết định.

Chưa đủ căn cứ khẳng định toàn tập đúng hoặc mở rộng tự động. Người có trách nhiệm cần xem phần ảnh hưởng, điều kiện bắt buộc và phạm vi quyết định. Không tự suy nguyên nhân là bảng ngưỡng khi chưa có bằng chứng, cũng không bỏ qua toàn luồng vì một hàm đã PASS.

### Bài 5

| Ca | Kết quả/câu hỏi/bằng chứng phù hợp |
|---|---|
| Hoàn tiền | mong đợi đã hoàn 500000, còn 400000 đồng. Hỏi cách nhận diện cùng ý định, trạng thái chưa rõ và đối soát; kiểm tra lần đầu/gửi lại cùng kết quả không tạo hoàn thêm. Đồng ý khóa trên tài liệu chưa chứng minh thực thi hoặc tổng tiền thực. |
| Fit-Gap | chỉ hai CRM, cùng nhu cầu/tiêu chí; thu bằng chứng đáp ứng và khoảng trống, có thể thử một hành trình/tích hợp quan trọng. Chưa có dữ liệu thì chưa chọn bên thắng; một demo chưa chứng minh mọi nhu cầu hoặc chi phí giải quyết khoảng trống. |
| Nhà cung cấp | hai hồ sơ đã chứng minh đủ điều kiện mới vào tập chấm của lần xét; hồ sơ chưa chứng minh bị loại trước. Hỏi loại bằng chứng/người xét/quyền xét lại; kiểm tra không cho điểm khác bù điều kiện bắt buộc. Chưa có điểm thì chưa xếp hai bên còn lại; prototype công cụ không chứng minh hồ sơ thực đạt. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất; E3 trùng, E2 muộn theo giả định nguồn. Hỏi hợp đồng mã/thứ tự/tập kỳ vọng/thời hạn và trách nhiệm đối soát; kiểm tra tác động không lặp, trạng thái không bị cập nhật sai vì thứ tự nhận. Chưa thấy E2 lúc mới nhận E3 chưa đủ gọi mất; sau chuỗi đầy đủ E2 đã đến. Tài liệu chưa chứng minh log, trạng thái và tác động thực thi. |

## 13. Những dấu hiệu cần điều chỉnh cách cộng tác

| Dấu hiệu | Điều chỉnh đề xuất |
|---|---|
| Discovery chỉ tạo tài liệu rồi chuyển cho người xây | cho các chuyên môn cùng tiếp cận câu hỏi, dữ kiện, lựa chọn và kết quả |
| Mỗi sprint đều chờ BA giải thích lại cùng thuật ngữ | giữ từ vựng, ví dụ/phản ví dụ và nguồn xác nhận dùng chung |
| Prototype được gọi là “đã xác nhận toàn bộ” | ghi rõ câu hỏi đã thử, phần mô phỏng, giới hạn và bằng chứng còn cần |
| Người xây phát hiện dữ kiện sai nhưng không ai cập nhật mô hình | đưa phát hiện vào quyết định và các liên kết bị ảnh hưởng |
| Điều chưa rõ bị biến thành giá trị mặc định | làm rõ hợp đồng, nhánh chưa biết và trách nhiệm; chưa tạo hành vi không có căn cứ |
| Chỉ đo tốc độ đóng story | bổ sung kết quả, lỗi, hỗ trợ, chất lượng dữ liệu và câu hỏi còn mở |
| Discovery được dùng để trì hoãn vô hạn | chọn câu hỏi ảnh hưởng quyết định kế tiếp, cách học và điểm xem lại |
| Delivery được dùng để bỏ điều kiện bắt buộc | giữ hành trình đúng trong phạm vi dùng; giảm bề rộng hoặc đổi phương án có trách nhiệm |
| Dữ liệu sau dùng không quay lại backlog | gắn mỗi phát hiện với quyết định, việc tiếp theo và người nhận |

BA tạo giá trị khi giúp nhóm duy trì cùng một hiểu biết có căn cứ: đang giải quyết điều gì, biết được gì, còn chưa rõ gì, vì sao chọn phương án này và kết quả thực đã nói gì. Việc học và xây tiếp tục tác động qua lại; quyết định được cập nhật cùng bằng chứng thay vì chỉ tăng số tài liệu bàn giao.
