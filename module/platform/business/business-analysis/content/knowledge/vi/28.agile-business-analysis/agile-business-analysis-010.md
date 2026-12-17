# Dùng ví dụ và phản ví dụ trong buổi trao đổi giữa BA, lập trình viên và QA

## 1. Mục tiêu: làm lộ cách hiểu trước khi nó thành hành vi hệ thống

Câu “hồ sơ đủ điều kiện thì chuyển đúng cấp” nghe rõ nhưng chưa trả lời số tiền nào hợp lệ, đủ chứng từ nghĩa là gì, đúng 20 triệu thuộc cấp nào và có được tạo tác vụ khi đang yêu cầu bổ sung không. BA, lập trình viên và QA có thể cùng đồng ý với câu đó trong khi hình dung ba hành vi khác nhau.

Một ví dụ cụ thể buộc nhóm nói về cùng dữ kiện và cùng kết quả. Một phản ví dụ giúp chỉ ra vì sao một diễn giải có vẻ hợp lý lại sai hoặc quá rộng. Khi kết hợp hai cách này, nhóm có thể phát hiện điều chưa biết, thu hẹp phạm vi và thống nhất bằng chứng cần kiểm tra.

Sau bài này, bạn có thể:

- viết ví dụ có bối cảnh, dữ kiện, hành động và kết quả quan sát được;
- dùng phản ví dụ để kiểm tra một phát biểu hoặc cách diễn giải;
- phân biệt phản ví dụ, dữ liệu không hợp lệ và câu hỏi chưa có chuẩn;
- điều phối trao đổi giữa góc nhìn nghiệp vụ, phát triển và kiểm thử;
- giữ liên kết từ quy tắc tới ví dụ, câu hỏi, quyết định và kiểm tra;
- kiểm tra cả kết quả lẫn hành động không được xảy ra;
- biết giới hạn của bộ ví dụ và bổ sung bằng chứng phù hợp.

**Quy ước:** các mã, lời thoại, thời lượng, cơ chế và số liệu bổ sung trong bài đều là giả lập hoặc đề xuất học tập. Không có buổi trao đổi, kiểm thử hay triển khai thật được ghi nhận ở đây. Khi áp dụng, cần dùng nguồn và dữ kiện đã xác minh. Dữ kiện bắt buộc của bài phiếu được nêu riêng tại mục 4; các tình huống khác là độc lập.

## 2. Ví dụ, phản ví dụ và câu hỏi mở

### 2.1. Một ví dụ tốt cho biết điều gì?

Ví dụ là một trường hợp cụ thể làm rõ một hành vi hoặc quy tắc. Cấu trúc đề xuất:

```text
Mã ví dụ và quy tắc/câu hỏi liên quan:
Bối cảnh, phạm vi và trạng thái ban đầu:
Dữ kiện đầu vào có nghĩa rõ:
Hành động hoặc sự kiện:
Kết quả mong đợi có căn cứ:
Hành động/trạng thái không được có:
Nguồn chuẩn, giả định và phần chưa rõ:
```

Ví dụ “phiếu tiền 20000000 đồng, đã xác minh đủ chứng từ, khi tiếp nhận thì chọn giám đốc” cụ thể hơn “phiếu lớn đi cấp cao”. Nếu cần kiểm tra tác vụ, phải nói rõ tác vụ nào được hoặc không được tạo. “Xử lý đúng” chưa phải kết quả đủ rõ.

Không cần mọi ví dụ chứa toàn bộ thông tin của hệ thống. Giữ những chi tiết ảnh hưởng ý nghĩa; bỏ tên người, màu nút hoặc thời điểm không liên quan. Nhưng không bỏ trạng thái chứng từ rồi ngầm hiểu đủ, vì điều đó làm thay đổi kết quả.

### 2.2. Phản ví dụ nhắm vào một phát biểu cụ thể

Phản ví dụ là trường hợp làm một phát biểu không còn đúng. Cần nêu đang phản bác điều gì.

Ví dụ phát biểu sai:

> “Mọi phiếu từ 20 triệu đều chọn giám đốc.”

Phản ví dụ: tiền `20000000` hợp lệ nhưng thiếu chứng từ. Theo dữ kiện bài, phải trả bổ sung trước khi chọn cấp. Trường hợp đó bác cách nói đã bỏ điều kiện chứng từ; nó không bác quy tắc “phiếu hợp lệ và đủ chứng từ từ 20 triệu thuộc giám đốc”.

Cách dùng đề xuất:

1. Nêu phát biểu hoặc giả định đang kiểm tra.
2. Đưa dữ kiện cụ thể mà phát biểu đó bao gồm.
3. Tính/đối chiếu kết quả theo nguồn chuẩn.
4. Chỉ ra chỗ khác nhau và sửa phát biểu.
5. Giữ ví dụ như một điểm kiểm tra chống hiểu sai lặp lại.

Không gắn nhãn “phản ví dụ” cho một kết quả tự nghĩ ra rồi coi nó là chuẩn. Nếu chưa có nguồn, đó có thể là giả thuyết hoặc câu hỏi, cần được xác nhận.

### 2.3. Phản ví dụ không đồng nghĩa dữ liệu không hợp lệ

| Khái niệm | Ví dụ trong bài | Ý nghĩa |
|---|---|---|
| Ví dụ hành vi được phép | tiền 12000000, đủ chứng từ → trưởng bộ phận | minh họa đường hợp lệ |
| Ví dụ đầu vào không hợp lệ | tiền -100 → kết quả sai tiền, chưa có cấp | hệ thống từ chối đúng là hành vi mong đợi |
| Phản ví dụ cho diễn giải sai | đúng 20000000 và đủ chứng từ bác câu “đến 20 triệu vẫn trưởng bộ phận” | dữ liệu hợp lệ vẫn có thể phản bác một phát biểu |
| Ví dụ về hành động bị cấm | thiếu chứng từ nhưng vẫn tạo tác vụ duyệt | mô tả điều không được xảy ra, không phải expected chấp nhận |
| Câu hỏi mở | trường tiền dạng chuỗi có được hợp đồng nhận không? | chưa tự gán PASS/FAIL nếu chuẩn còn thiếu |

Một “negative test” thường nói về tình huống không hợp lệ hoặc ngoại lệ, tùy cách gọi của nhóm. Không cần tranh nhãn; cần ghi đầu vào, chuẩn và điều mong đợi. Dữ liệu sai không có nghĩa bài kiểm tra phải thất bại: kiểm tra có thể đạt khi hệ thống chặn đúng.

## 3. Ba góc nhìn trong cùng một cuộc trao đổi

Agile Alliance mô tả Three Amigos qua ba góc nhìn nghiệp vụ, phát triển và kiểm thử nhằm cùng làm rõ công việc và cách biết nó được thực hiện đúng. Đó là ba góc nhìn, không bắt buộc đúng ba người hoặc chỉ một nghi thức họp cố định. Xem [Agile Alliance — Three Amigos](https://agilealliance.org/glossary/three-amigos/).

### 3.1. Mỗi bên đóng góp gì?

| Góc nhìn | Câu hỏi hữu ích | Cần tránh |
|---|---|---|
| BA/nghiệp vụ | đang giải quyết điều gì; quy tắc có nguồn nào; thuật ngữ và ngoại lệ có nghĩa gì? | đọc lại tài liệu rồi xem mọi người im lặng là đồng ý |
| Lập trình viên | dữ kiện có từ đâu; trạng thái và lỗi biểu diễn thế nào; hành động ở hệ thống nào; có thực thi được không? | tự chọn giá trị mặc định để lấp điều chưa rõ |
| QA/kiểm thử | biên, tổ hợp, trình tự và trạng thái nào phân biệt được đúng/sai; cần quan sát gì? | chỉ kiểm tra những ca dễ hoặc chép actual thành expected |

Chất lượng và hiểu biết chung không thuộc riêng QA. BA không tự có quyền đổi chính sách; lập trình viên không tự quyết nghĩa của trường nghiệp vụ; QA không tạo chuẩn chỉ từ hành vi hiện tại. Khi cần, mời người dùng, chủ sở hữu quy tắc, bên nguồn hoặc vận hành vào đúng câu hỏi.

Một người có thể đóng nhiều góc nhìn; điều quan trọng là các câu hỏi được đặt ra. Không cần kéo toàn bộ tổ chức vào mọi chi tiết. Nếu người có nguồn/ quyền chưa tham gia, ghi việc cần xác nhận và người theo dõi thay vì đoán thay họ.

### 3.2. Dùng ví dụ để khám phá, không để phân xử ai thắng

Hỏi “với dữ kiện này, hệ thống nên làm gì và dựa vào đâu?” giúp đưa tranh luận về hành vi cụ thể. Khi hai bên khác kết quả, ghi cả hai cách hiểu, đối chiếu nguồn và xác định khoảng trống.

Nếu mọi người đồng thuận nhưng nguồn không rõ, vẫn chưa có căn cứ chắc. Nếu một người chỉ ra phản ví dụ, đó là cơ hội sửa cách hiểu, không phải lý do quy trách nhiệm. Những câu hỏi được giữ minh bạch giúp giảm khả năng lỗi bị phát hiện muộn.

## 4. Dữ kiện xuyên suốt: tiền, chứng từ và cấp duyệt

### 4.1. Quy tắc bắt buộc

Dùng dữ liệu giả lập sau:

1. Trước tiên kiểm tra số tiền là số nguyên dương theo đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng; giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn tiền có phần lẻ để đi tiếp. Chọn cấp không đồng nghĩa chọn cá nhân cụ thể, phê duyệt xong hoặc thanh toán.

Trong bài, `FULL` nghĩa **đã xác minh đủ** theo danh mục áp dụng; `MISSING` nghĩa thiếu. Có tệp chưa tự là đủ. Cách biểu diễn thật và trách nhiệm xác minh cần hợp đồng/nguồn phù hợp.

`UNKNOWN` hoặc lỗi nguồn chưa được dữ kiện ban đầu quy định đầy đủ. Bài đề xuất giữ để xác minh và chưa chọn cấp; cần người sở hữu xác nhận cách này khi áp dụng. Không tự biến mọi trạng thái không phải `MISSING` thành `FULL`.

### 4.2. Các phát biểu cần thử bằng phản ví dụ

| Phát biểu cần kiểm tra | Phản ví dụ/điểm phân biệt | Diễn đạt đúng hơn |
|---|---|---|
| “Từ 20 triệu là giám đốc” không kèm điều kiện | 20000000 nhưng thiếu chứng từ | chỉ chọn giám đốc khi tiền hợp lệ và đủ chứng từ |
| “Đến 20 triệu là trưởng bộ phận” | 20000000/FULL | trưởng bộ phận chỉ dưới 20000000 |
| “Có tệp là đủ” | có tệp nhưng thiếu một tài liệu bắt buộc hoặc chưa xác minh | dùng kết quả xác minh đủ theo danh mục, không suy từ tệp |
| “Tiền dương là hợp lệ” | 12500000.50 | cần nguyên dương theo đồng |
| “Trả bổ sung trên màn hình là đủ” | cùng lúc backend vẫn có cấp/tác vụ duyệt | kết quả bổ sung và chưa chọn cấp/tạo việc duyệt phải nhất quán |
| “Sửa lại cấp thì không còn sai lần đầu” | lịch sử cho thấy cấp đầu sai, sau mới sửa | giữ cấp lần đầu và phân biệt với cấp hiện tại |
| “Không có mốc bắt đầu thì chờ bằng 0” | phiếu còn mở đã xác nhận từ sáng | chưa có chờ đã kết thúc; báo tuổi mở riêng |

Phản ví dụ có thể cho thấy thiếu điều kiện, sai biên, sai nghĩa dữ kiện hoặc thiếu quan sát tác động. Khi sửa một câu, cần xem mô hình, hợp đồng, story, ca và báo cáo liên quan; không chỉ sửa lời nói trong buổi họp.

### 4.3. Bộ ví dụ nền để cùng đọc

Các mã được đặt giả lập. Đây là kết quả chuẩn của tình huống/đề xuất đã gắn nhãn, chưa phải kết quả kiểm thử thực tế.

| Mã | Tiền đồng | Chứng từ | Kết quả mong đợi | Điều không được xảy ra |
|---|---:|---|---|---|
| E01 | 12000000 | FULL | chọn trưởng bộ phận | chọn giám đốc |
| E02 | 19999999 | FULL | chọn trưởng bộ phận | coi đây là từ 20 triệu |
| E03 | 20000000 | FULL | chọn giám đốc | chọn trưởng bộ phận |
| E04 | 20000001 | FULL | chọn giám đốc | chọn trưởng bộ phận |
| E05 | 12000000 | MISSING | trả bổ sung, cấp rỗng | tạo tác vụ duyệt |
| E06 | 20000000 | MISSING | trả bổ sung, cấp rỗng | chọn giám đốc vì chỉ xét tiền |
| E07 | 0 | FULL | tiền không hợp lệ, chưa có cấp | tiếp tục vào cấp duyệt |
| E08 | -100 | MISSING | sai tiền trước, chưa có cấp | bỏ qua tiền để trả kết quả chỉ theo chứng từ |
| E09 | 12500000.50 | FULL | tiền không nguyên đồng, chưa có cấp | làm tròn rồi định tuyến |
| E10 | thiếu giá trị | FULL | thiếu/không hợp lệ tiền theo hợp đồng, chưa có cấp | tự điền tiền hoặc cấp mặc định |
| E11 | 12000000 | UNKNOWN | theo đề xuất: cần xác minh, chưa có cấp | tự coi đủ vì không phải MISSING |

Chuẩn cụ thể cho kiểu dữ liệu, mã lỗi, trường bắt buộc và giới hạn miền phải theo hợp đồng được xác nhận. E10/E11 nhắc phần cần làm rõ, không áp một schema kỹ thuật tự tạo cho mọi hệ thống.

E08 giúp bàn về thứ tự tiền trước chứng từ; chỉ thấy cấp rỗng chưa đủ phân biệt mọi cách thực thi. Cần xem loại kết quả, dấu vết thứ tự hoặc tác động bên ngoài theo yêu cầu để chứng minh hệ thống không bỏ qua bước tiền. Không suy rằng mọi kiểm tra nội bộ đều đúng chỉ từ một nhãn cuối.
## 5. Tổ chức một buổi trao đổi có đầu ra rõ

### 5.1. Chuẩn bị một lát và các nguồn liên quan

Chọn phạm vi đủ nhỏ để bàn sâu: ví dụ tiếp nhận một loại phiếu qua một kênh, gồm kết quả sai tiền, bổ sung và đủ điều kiện. Nêu mục tiêu, phần ngoài phạm vi và các quy tắc có nguồn trước khi bắt đầu.

Chuẩn bị đề xuất:

- mô tả nhu cầu và hành trình đang xét;
- nguồn quy tắc, danh mục/thuật ngữ và phiên bản áp dụng;
- vài ví dụ có chủ đích, gồm biên hoặc phản ví dụ quan trọng;
- dữ kiện còn thiếu và người có thể xác nhận;
- cách ghi quy tắc, ví dụ, câu hỏi và quyết định trong công cụ chung.

Dùng dữ liệu giả lập hoặc dữ liệu đã được phép cho mục đích trao đổi; chỉ giữ chi tiết cần thiết. Không cần đưa mọi hồ sơ vào một buổi. Không chọn toàn ca dễ chỉ để kết thúc nhanh.

### 5.2. Phân loại thông tin khi đang nói

Example Mapping của Cucumber gợi ý giữ riêng story, quy tắc, ví dụ và câu hỏi/giả định để làm rõ hành vi; những ý mới ngoài phạm vi cũng được ghi nhận. Có thể dùng thẻ, bảng hoặc công cụ điện tử; màu thẻ là phương tiện, không quyết định chất lượng trao đổi. Xem [Cucumber — Example Mapping](https://cucumber.io/docs/bdd/example-mapping/).

Một bảng đề xuất cho bài phiếu:

| Loại | Nội dung giả lập | Liên kết/việc cần làm |
|---|---|---|
| Lát đang xét | người nộp nhận kết quả tiếp nhận và phiếu đủ điều kiện đến đúng cấp | phạm vi loại phiếu, đơn vị, kênh |
| Quy tắc R1 | tiền nguyên dương trước | E07–E10, hợp đồng dữ liệu |
| Quy tắc R2 | thiếu chứng từ trả bổ sung trước cấp | E05–E06, ý nghĩa MISSING/FULL |
| Quy tắc R3 | dưới/từ 20 triệu khi đủ điều kiện | E01–E04, tác vụ/ánh xạ vai trò |
| Câu hỏi Q1 | ai xác minh và ghi FULL, nguồn có tệp có đủ nghĩa không? | người theo dõi, nguồn trả lời, phần bị chặn |
| Câu hỏi Q2 | lỗi nguồn chứng từ được biểu diễn và giữ hồ sơ thế nào? | chưa chọn mặc định; cần quyết định có căn cứ |
| Ngoài phạm vi hiện tại | thêm loại phiếu/danh mục khác | ghi backlog và giả định, chưa mở rộng ngầm |

Một câu hỏi không tự thành quy tắc chỉ vì được ghi trên bảng. Khi đã có câu trả lời, lưu nguồn/quyết định, cập nhật ví dụ và những phần bị ảnh hưởng. Không chỉ xóa thẻ đỏ rồi coi đã giải quyết.

### 5.3. Nhịp trao đổi đề xuất

Có thể thỏa thuận một khoảng thời gian ngắn và xem lại khi hết thời gian; bài không đặt một thời lượng chuẩn cho mọi nhóm. Trình tự hữu ích:

1. BA/nghiệp vụ nêu kết quả cần đạt và quy tắc có căn cứ.
2. Mỗi bên tự diễn giải một ví dụ để thấy chỗ khác nhau.
3. Cùng kiểm tra một phản ví dụ hoặc biên quan trọng.
4. Lập trình viên chỉ ra dữ kiện, hành động và giới hạn thực thi liên quan.
5. QA đề xuất điều cần quan sát và ca phân biệt cách hiểu.
6. Ghi câu hỏi, người theo dõi và tác động tới phạm vi.
7. Đọc lại những gì đã thống nhất, còn mở và bước tiếp theo.

Không cần đợi đến một cuộc họp định kỳ nếu đang có câu hỏi chặn công việc. Cũng không cần bàn mọi chi tiết triển khai trong buổi làm rõ hành vi. Chi tiết kỹ thuật có thể tách tiếp nếu đã giữ rõ yêu cầu và bằng chứng cần có.

### 5.4. Một đoạn hội thoại giả lập

> **BA:** Với 20 triệu và đủ chứng từ, kết quả là giám đốc. Nhưng trước đó vẫn phải kiểm tra tiền và chứng từ.
>
> **Lập trình viên:** Nguồn hiện trả `hasAttachment=true`. Ta có thể coi là đủ không?
>
> **QA:** Nếu có tệp nhưng thiếu một tài liệu bắt buộc, đầu ra cần là gì? Và ai xác minh?
>
> **BA:** Theo quy tắc, thiếu phải trả bổ sung. Chưa có căn cứ coi trường có tệp là FULL. Ghi Q1 và mời bên nguồn/người giữ danh mục xác nhận.
>
> **Lập trình viên:** Trong lúc đó có thể làm phần kiểm tra tiền và ca biên trong môi trường thử. Phần định tuyến thật chưa được dựa vào ánh xạ chưa rõ.
>
> **QA:** Với E06, ngoài thông báo bổ sung tôi cần kiểm tra cấp rỗng và chưa tạo việc duyệt. Nếu tác vụ bất đồng bộ, cần thống nhất cách theo dõi tới lúc có thể kết luận.

Giá trị của đoạn trao đổi nằm ở phát hiện khoảng trống và hành động cụ thể. Chưa có kết quả thử PASS; cũng chưa có quyền thay quy tắc hoặc đưa luồng thiếu dữ kiện vào dùng thật.

### 5.5. Khi chưa thống nhất được kết quả

Phân loại lý do:

- **Nguồn đã rõ nhưng cách đọc khác:** đối chiếu điều kiện, đơn vị và ví dụ; sửa diễn đạt/mô hình.
- **Nguồn thiếu hoặc mâu thuẫn:** giữ câu hỏi và người có trách nhiệm xác nhận; chưa chọn một kết quả tùy tiện.
- **Thiết kế chưa khả thi:** ghi lựa chọn thay thế, phụ thuộc và ảnh hưởng; không tự hạ yêu cầu.
- **Đề nghị đổi chính sách:** cần nguồn và quyết định đúng quyền, phân biệt với làm rõ hiện trạng.
- **Kết quả thực khác chuẩn:** giữ bằng chứng và phần ảnh hưởng để xử lý, không sửa expected theo actual chỉ để hết tranh luận.

Có thể tiếp tục phần độc lập khi đã xác định ranh giới. Phần phụ thuộc câu hỏi chưa rõ cần điều kiện sử dụng phù hợp; không cần dừng vô hạn mọi công việc, cũng không đi tiếp bằng giá trị mặc định chưa được xác nhận.

## 6. Chọn ví dụ ít nhưng phân biệt được hành vi

### 6.1. Đại diện, biên và tổ hợp có chủ đích

Chọn ví dụ theo điều chúng giúp phân biệt:

| Mục đích | Ví dụ | Lý do giữ |
|---|---|---|
| Hành vi bình thường mỗi cấp | 12000000/FULL, 25000000/FULL | giúp đọc hai kết quả hợp lệ |
| Biên ngưỡng | 19999999/FULL, 20000000/FULL, 20000001/FULL | phân biệt `<` với `<=` và đơn vị |
| Tiền không hợp lệ | 0, số âm, phần lẻ, thiếu | phân biệt nguyên dương với chỉ dương hoặc giá trị mặc định |
| Ưu tiên bước tiền | -100/MISSING | thấy tiền sai được xử lý trước chứng từ |
| Chứng từ trước cấp | 20000000/MISSING | phân biệt chỉ xét ngưỡng với đầy đủ điều kiện |
| Trạng thái chưa rõ | 12000000/UNKNOWN | phát hiện nhánh mặc định và câu hỏi hợp đồng |
| Hành động bên ngoài | thiếu chứng từ và lịch sử tác vụ | phân biệt hiển thị đúng với thực thi toàn luồng |

Các số 25000000 và trạng thái kỹ thuật là bổ sung giả lập. Chọn theo miền dữ liệu thật khi áp dụng. Không lấy 11 ví dụ nền làm chứng nhận phủ mọi kiểu, miền, lỗi hay kênh.

### 6.2. Thay một yếu tố để nhìn ra nguyên nhân

Một cặp so sánh có chủ đích:

```text
A: 20000000 + FULL    → giám đốc
B: 20000000 + MISSING → bổ sung, chưa có cấp
```

Giữ cùng tiền và thay chứng từ giúp thấy điều kiện chứng từ có vai trò gì. Cặp `19999999/FULL` và `20000000/FULL` làm rõ biên. Khi cùng lúc thay tiền, đơn vị, chứng từ và kênh, khó biết yếu tố nào đang giải thích kết quả.

Sau các cặp đơn giản vẫn cần xem tổ hợp và trình tự quan trọng. Không dùng nguyên tắc “một yếu tố” để bỏ qua tình huống nhiều lỗi đồng thời, gửi lại hoặc cập nhật dữ kiện.

### 6.3. Ví dụ theo chuỗi trạng thái

Giả lập một hồ sơ có mã ổn định `P01`, ban đầu tiền 12000000, thiếu chứng từ. Kết quả đầu là trả bổ sung, chưa có cấp. Sau đó người nộp gửi lại, dữ kiện áp dụng đổi thành 20000000 và chứng từ được xác minh đủ.

Câu hỏi cần cùng trả lời:

- gửi lại giữ mã hồ sơ hay có liên kết với lần trước;
- dữ kiện nào được đánh giá lại, phiên bản quy tắc nào áp dụng;
- có kiểm tra tiền trước, rồi chứng từ, rồi mới chọn giám đốc theo dữ kiện mới không;
- lịch sử lần nộp/bổ sung và cấp được giữ ra sao;
- làm sao tránh tạo hai việc ngoài ý muốn khi gửi lại/gửi trùng;
- bắt đầu hàng đợi cấp duyệt ở mốc nào.

Bài đề xuất đánh giá lại theo dữ kiện/phiên bản áp dụng được xác nhận; không dùng kết quả cũ máy móc. Lần tiếp nhận thiếu chứng từ chưa có cấp. Việc sau đó đủ điều kiện chọn giám đốc không được báo là “sửa sai cấp” nếu trước đó chưa chọn cấp. Nếu thực tế từng chọn sai, lịch sử không bị xóa bởi lần sau.

Định danh, quy tắc phiên bản và cách gửi lại là lựa chọn cần hợp đồng/người sở hữu xác nhận, không phải kiến trúc mặc định cho mọi hệ thống.

### 6.4. Phân biệt quy tắc, quyết định, tác vụ và giao diện

Một ví dụ có thể cần nhiều lớp quan sát:

1. Đầu vào có nghĩa đúng theo hợp đồng.
2. Kết quả tiếp nhận và cấp được tính đúng.
3. Tác vụ/trạng thái ngoài hệ thống được tạo hoặc không tạo đúng.
4. Người dùng nhận thông báo phù hợp.
5. Dấu vết đủ để đối soát và đo.

Một bài kiểm tra hàm/bảng quyết định giúp cô lập logic, nhưng chưa chứng minh adapter, kênh và tác vụ. Kiểm tra giao diện có thể cho thấy thông báo mà chưa thấy hàng đợi phía sau. Nhóm chọn lớp kiểm tra theo rủi ro và kết luận cần đưa ra, giữ liên kết với cùng bộ ví dụ thay vì giả định một lớp thay mọi lớp.

## 7. Chuyển ví dụ thành đặc tả và kiểm tra có thể dùng chung

### 7.1. Dạng Bối cảnh – Khi – Thì

Có thể diễn đạt bằng bảng hoặc ngôn ngữ có cấu trúc. Ví dụ dưới chỉ là đặc tả đọc được, chưa là tệp chạy tự động:

```text
Ví dụ E06 — Chứng từ được kiểm tra trước chọn cấp
Bối cảnh: phiếu trong phạm vi, tiền 20000000 đồng hợp lệ,
          kết quả xác minh là thiếu chứng từ.
Khi: phiếu được tiếp nhận theo luồng đang xét.
Thì: trả kết quả cần bổ sung với hướng dẫn phù hợp;
     cấp duyệt rỗng;
     không tạo tác vụ duyệt cho lần tiếp nhận này;
     giữ dấu vết để đối soát kết quả.
Nguồn: quy tắc tình huống đã cho.
```

Các mã phản hồi, nội dung hướng dẫn, khóa/tác vụ và vị trí log cần được cụ thể hóa theo hợp đồng thật. Đừng tự tạo schema chỉ để mọi ví dụ có code.

Một ví dụ khác:

```text
Ví dụ E03 — Đúng biên thuộc giám đốc
Bối cảnh: phiếu hợp lệ, tiền 20000000 đồng,
          chứng từ đã xác minh đủ theo danh mục áp dụng.
Khi: đánh giá chọn cấp trong luồng được xác nhận.
Thì: cấp là giám đốc; không phải trưởng bộ phận.
Quan sát thêm nếu thuộc phạm vi:
     người được giao đúng vai trò nhận một tác vụ phù hợp,
     có cấp lần đầu và mốc hàng đợi đúng nghĩa.
```

Giữ điều kiện nghiệp vụ trong bối cảnh; tránh ghi chuỗi click dài khi điều muốn làm rõ là quy tắc. Chi tiết thao tác có thể thuộc kiểm tra tương tác riêng.

### 7.2. Thống nhất cách quan sát “không xảy ra”

“Không tạo tác vụ duyệt” cần bằng chứng phù hợp. Nhóm xác định phạm vi khóa hồ sơ/lần tiếp nhận, nơi kiểm tra, trạng thái xử lý và điều kiện hoàn tất quan sát. Nếu có hàng đợi bất đồng bộ, nhìn ngay sau phản hồi chưa chứng minh không có tác vụ tới muộn.

Cần thỏa thuận thời hạn/điều kiện theo hợp đồng và cơ chế đối soát; bài không tự đặt số giây chung. Một cuộc gọi lỗi hoặc thử chưa chạy xong là kết quả thực thi lỗi/chưa kết luận, không được ghi thành nghiệp vụ đã chặn đúng.

Khi kiểm tra trên dữ liệu thử, giữ rõ nơi cô lập và tác vụ thử. Khi đánh giá hệ thống thật, không tự tạo giao dịch thật chỉ để có một ví dụ; dùng phạm vi và dữ liệu đã được phép.

### 7.3. Chuẩn mong đợi cần độc lập với kết quả thực

Đề xuất ghi riêng:

| Trường | Ý nghĩa |
|---|---|
| Expected | hành vi có nguồn/quyết định xác nhận, phiên bản và điều kiện rõ |
| Actual | điều quan sát được tại bản/kênh/lần chạy cụ thể |
| Evidence | dữ kiện, mã liên kết, đầu ra/tác vụ/log đủ tái kiểm tra |
| Status | đạt, không khớp, bị chặn, chưa chạy hoặc chưa đủ kết luận theo quy ước nhóm |
| Open question | thiếu chuẩn, thiếu dữ kiện hoặc kết quả cần xác minh |

Không có chuẩn thì chưa tự gọi actual là đúng. Có chuẩn nhưng thiếu log thì chưa tự gọi đúng hoặc sai toàn bộ. Khi actual mâu thuẫn expected, xác định dữ kiện/phiên bản/chuẩn trước; sửa lỗi hoặc cập nhật yêu cầu theo quyết định có căn cứ, không viết đè lịch sử.

### 7.4. Liên kết và duy trì bộ ví dụ

Một mã ví dụ nên liên kết được tới quy tắc, item, nguồn, câu hỏi, quyết định và kết quả kiểm tra. Nếu thay đổi quy tắc, xem ví dụ nào bị ảnh hưởng và hiệu lực đối với hồ sơ đang mở. Trong tình huống này, ngưỡng 20 triệu là dữ kiện cố định; buổi trao đổi không tự có quyền đổi nó.

Tự động hóa có thể giúp lặp lại kiểm tra sau khi đã thống nhất hành vi và cơ chế phù hợp. Chạy tự động không giải quyết chuẩn sai hoặc dữ kiện sai nghĩa. Một số câu hỏi sử dụng/vận hành còn cần quan sát, trao đổi hoặc thử ngoài bộ ca tự động.

Không cần tự động hóa mọi ví dụ ngay. Chọn theo giá trị kiểm tra lặp, mức rủi ro và chi phí duy trì. Ví dụ được dùng để trao đổi vẫn có ích nếu nguồn, kết quả và giới hạn được giữ rõ.
## 8. Dùng ví dụ để thống nhất số đo

### 8.1. Phản ví dụ cho “chưa xử lý nghĩa là chờ 0”

Định nghĩa đề xuất cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi ở sau điều kiện tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Nếu cần đo chờ tiếp nhận hoặc bổ sung, đặt chỉ số riêng và giữ mốc rõ.

Ví dụ giả lập, cùng ngày/múi giờ:

| Hồ sơ | Vào hàng đợi | Bắt đầu xử lý | Tình trạng lúc 11:00 | Kết quả phù hợp |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | đã bắt đầu | chờ đã kết thúc 30 phút |
| W2 | 08:10 | chưa bắt đầu | đang mở đã xác nhận | tuổi mở 170 phút; chưa có chờ đã kết thúc |
| W3 | 08:20 | thiếu mốc | trạng thái chưa rõ | cần xác minh, chưa tự coi còn mở hoặc chờ 0 |

W2 phản bác cách tính điền 0 cho mọi ca chưa bắt đầu; W3 phản bác suy luận “không có mốc nghĩa là chắc đang chờ”. Không trộn 170 với 30 như cùng loại số đo. Báo số ca đã bắt đầu, còn mở, chưa rõ và phạm vi thời gian để người đọc đánh giá được kết quả.

### 8.2. Phản ví dụ cho “sửa cấp rồi thì lần đầu đúng”

Giả lập một phiếu đủ điều kiện đúng 20 triệu được chọn trưởng bộ phận lúc đầu, sau sửa giám đốc. Cấp hiện tại đúng không xóa sai cấp lần đầu. Cần giữ dữ kiện áp dụng, phiên bản, thời điểm và lịch sử.

Nếu số tiền thay đổi hợp lệ từ dưới 20 triệu sang 20 triệu ở một lần đánh giá mới, việc đổi cấp có thể là đúng theo dữ kiện mới; không tự gọi mọi thay đổi là lỗi. Ví dụ có lịch sử giúp nhóm tách hai tình huống này.

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  phiếu tiền hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / phiếu tiền hợp lệ, đủ chứng từ đã định tuyến lần đầu × 100%
```

Phiếu sai tiền/thiếu chứng từ vẫn được chọn cấp là vi phạm tiếp nhận riêng. Chúng không nằm trong mẫu số phiếu đủ điều kiện nhưng phải được báo nếu có, không bị che khỏi đánh giá toàn luồng.

### 8.3. Ví dụ có log thiếu để kiểm tra mẫu số

Tập giả lập độc lập gồm 60 phiếu duy nhất tại lần tiếp nhận đang xét:

| Nhóm | Số phiếu | Bằng chứng giả lập |
|---|---:|---|
| Sai tiền | 6 | chặn trước cấp |
| Tiền hợp lệ thiếu chứng từ | 14 | trả bổ sung trước cấp |
| Hợp lệ đủ chứng từ | 40 | 38 có log cấp lần đầu; 2 thiếu log |
| Trong 38 đủ log | — | 37 đúng, 1 sai cấp |

Sai cấp **quan sát được** là `1/38 × 100% ≈ 2.63%`. Độ bao phủ log cấp lần đầu là `38/40 × 100% = 95%`. Chưa đủ căn cứ báo tỷ lệ toàn bộ 40; không tính `1/40` như hai phiếu thiếu log đều đúng hoặc dùng tổng 60 làm mẫu số chỉ số này.

Độ bao phủ 95% là kết quả của số liệu giả lập, không là ngưỡng chấp nhận được đặt ra. Nếu không có phiếu trong mẫu số, ghi chưa có dữ liệu phù hợp thay vì 0%.

Một câu hỏi dùng trong buổi trao đổi:

> “Nếu hai phiếu thiếu log thực ra sai cấp, câu báo tỷ lệ toàn tập có còn đúng không? Chúng ta cần gì để xác định cấp thực tế và vì sao log thiếu?”

Câu hỏi đó làm lộ giả định “thiếu là đúng”. Không cần đoán hai phiếu sai; giữ trạng thái chưa biết, đối soát và xử lý vấn đề. Một ca sai cần phân tích nguyên nhân/phần ảnh hưởng và khắc phục phù hợp, không được xem tỷ lệ nhỏ là quyền vi phạm.

Các bộ ví dụ về số đo giúp thống nhất phép tính và dữ liệu cần giữ. Chúng chưa chứng minh giải pháp thực giảm chờ/sai cấp. Muốn nói cải thiện cần đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và xem lưu lượng, cơ cấu phiếu, nhân sự, hỗ trợ cùng các yếu tố khác.

## 9. Ví dụ và phản ví dụ trong bốn tình huống độc lập

Các ca dưới đây độc lập với nhau và với các tập phiếu. Mã, trạng thái và thiết kế bổ sung đều giả lập/đề xuất; không ghép số liệu hoặc biến các ca thành cùng một bộ hồ sơ.

### 9.1. Hoàn tiền: lần gửi khác ý định hoàn

Dữ kiện: đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000` đồng, yêu cầu thứ hai gửi trùng. Đặt mã giả lập `R1`, `R2`; lần gửi lại vẫn là `R2` theo khóa được xác nhận, không phải yêu cầu thứ ba.

| Bước mong đợi | Đã hoàn cộng dồn | Còn lại |
|---|---:|---:|
| Sau R1 hợp lệ 300000 | 300000 | 600000 |
| Sau R2 hợp lệ 200000 | 500000 | 400000 |
| Sau lần gửi lại của R2 | 500000 | 400000 |

Phát biểu cần phản bác: “mỗi lần nhận là một lần hoàn”. Lần gửi lại R2 là phản ví dụ vì cùng ý định, không được tạo hoàn thêm. Nếu thực thi thêm 200000 thì tổng sẽ thành 700000 và còn 200000, khác kết quả mong đợi của hai lần hoàn đã cho.

Câu hỏi cần làm rõ gồm khóa gắn với ý định, phạm vi/thời gian lưu, trạng thái chưa rõ và hành vi cùng khóa khác nội dung. “Cùng số tiền” chưa đủ nhận diện trùng vì hai yêu cầu độc lập có thể cùng số tiền. Gửi lại sau lỗi phản hồi cũng cần đối soát kết quả thực, không chỉ nhìn số lần gọi.

Ví dụ cần kiểm tra cả kết quả trả lại, trạng thái và tác động thực thi không lặp. Nếu xử lý đồng thời thuộc phạm vi, bổ sung ca phù hợp. Đây là thiết kế học tập, không thực hiện giao dịch hoàn tiền thật.

### 9.2. Fit-Gap: hai phương án CRM, cùng chuẩn so sánh

Dữ kiện: so sánh **hai phương án CRM**, đặt tên giả lập `CRM-A`, `CRM-B`. Dùng cùng nhu cầu, dữ kiện và chuẩn đáp ứng cho cả hai.

Ví dụ nhu cầu bổ sung giả lập: người phụ trách chuyển một yêu cầu chăm sóc sang nhóm khác và giữ lịch sử bàn giao. Nhóm có thể hỏi:

- trạng thái ban đầu, vai trò và dữ kiện nào cần có;
- chuyển xong ai nhận việc, lịch sử có gì, người dùng quan sát ra sao;
- phần nào đáp ứng sẵn, cấu hình, cần mở rộng hoặc chưa chứng minh;
- có thể kiểm chứng tuyên bố bằng cùng tình huống trên hai phương án không.

Phản ví dụ cho câu “có màn hình lịch sử là đáp ứng”: màn hình có nhưng không giữ người giao/nhận hoặc lịch sử bị viết đè theo yêu cầu giả lập. Trường hợp đó giúp làm rõ tiêu chí, không tự kết luận CRM nào thực sự có lỗi.

Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Một hành trình được thử không chứng minh toàn bộ CRM. Hai phương án này độc lập với ba hồ sơ nhà cung cấp dưới đây.

### 9.3. Nhà cung cấp: hồ sơ chưa chứng minh không được điểm bù

Dữ kiện: có **ba hồ sơ độc lập với Fit-Gap**, loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Giả lập `NCC-1`, `NCC-3` đã chứng minh đạt tập điều kiện bắt buộc, `NCC-2` chưa chứng minh một điều kiện.

Ví dụ chuẩn của lần xét này:

```text
NCC-1 → đủ điều kiện → được vào bước chấm
NCC-2 → chưa chứng minh đủ → loại khỏi bước chấm tại lần xét này
NCC-3 → đủ điều kiện → được vào bước chấm
```

Phát biểu cần phản bác: “cho NCC-2 điểm 0 ở điều kiện đó, giá tốt sẽ bù”. Điều kiện bắt buộc phải được xét trước; điểm tổng cao không biến hồ sơ chưa chứng minh thành đủ. Đây là phản ví dụ cho cách tính bù trừ, không là dữ kiện về giá thực của bất cứ bên nào.

Cần hỏi loại bằng chứng nào, ai xác nhận, thời điểm/phạm vi xét và cơ chế bổ sung/xét lại nếu được phép. Giữ lịch sử và lý do; chưa chứng minh tại một lần xét không có nghĩa mãi mãi không thể đáp ứng. Bài chưa cung cấp điểm/trọng số nên chưa xếp `NCC-1`, `NCC-3`.

### 9.4. API giao hàng: lần nhận, khóa và thứ tự nghiệp vụ

Dữ kiện: đối soát sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Bổ sung giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`; đích nhận:

```text
(WB001, E1), (WB001, E3), (WB001, E3), (WB001, E2)
```

Có bốn lần nhận, ba khóa sự kiện duy nhất theo cặp `(mã vận đơn, mã sự kiện)`. `E3` trùng; `E2` muộn. Thứ tự nghiệp vụ phải có căn cứ từ nguồn/hợp đồng, không suy chỉ từ tên mã hoặc thứ tự mạng.

Các phát biểu cần thử:

| Phát biểu quá rộng | Ví dụ/phản ví dụ làm rõ |
|---|---|
| Lần nhận nào cũng là sự kiện mới | lần E3 thứ hai có cùng khóa |
| Bản nhận sau luôn cập nhật thành trạng thái hiện tại | E2 cũ đến sau E3 có thể làm lùi sai nếu áp dụng mù theo thời điểm nhận |
| Chưa thấy E2 ngay sau E3 nghĩa là mất | E2 xuất hiện muộn trong chuỗi, cần kỳ vọng/thời hạn đối soát để nghi thiếu |
| Chỉ mã sự kiện là đủ cho mọi vận đơn | nếu hợp đồng cho phép mã lặp giữa các vận đơn, phải dùng cả vận đơn + sự kiện theo dữ kiện bài |

Lưu bốn lần nhận để điều tra có thể đi cùng một tác động cho cùng sự kiện theo thiết kế được xác nhận. Cùng khóa nhưng nội dung khác là xung đột cần xử lý theo hợp đồng, không tự coi bản nào cũng trùng hợp lệ.

Cách áp dụng sự kiện muộn cần theo ngữ nghĩa, thứ tự và nhu cầu lịch sử đã xác nhận. Không cập nhật lùi chỉ vì nhận sau; cũng không tự bỏ mọi thông tin của sự kiện muộn nếu còn cần.

Sau cả chuỗi, E2 đã đến trong tập kỳ vọng. Nếu đang ở thời điểm chỉ có E1, E3, E3, cần nguồn kỳ vọng và thời hạn chờ/đối soát thỏa thuận để nghi thất lạc. Mã sự kiện rỗng trong một bản nhận là lỗi dữ liệu khác với một sự kiện không đến. Thử chuỗi này chưa chứng minh mọi nguồn/vận đơn hoặc mọi cơ chế khôi phục.

## 10. Đầu ra và tiêu chí kết thúc cuộc trao đổi

Một buổi có ích không cần mọi câu hỏi tương lai đều hết. Cần đủ rõ cho quyết định kế tiếp và biết giới hạn của phần chưa rõ.

Đầu ra đề xuất:

- phạm vi và mục tiêu đang xét;
- quy tắc có nguồn, thuật ngữ và điều kiện áp dụng;
- các ví dụ có chuẩn và phản ví dụ cho cách hiểu sai quan trọng;
- câu hỏi mở, người theo dõi, nguồn cần và phần công việc bị ảnh hưởng;
- quyết định và giả định còn lại, đúng quyền;
- hành động tiếp theo: làm rõ, chia lại, xây, kiểm tra hoặc chưa dùng phần phụ thuộc;
- liên kết tới item/mô hình/hợp đồng/ca để cập nhật chung.

Khi quy tắc chưa rõ hoặc nguồn dữ kiện chưa đủ nghĩa, phần phụ thuộc chưa được đưa vào sử dụng bằng cách đoán. Có thể tiếp tục phần độc lập hoặc chọn phương án thay thế phù hợp. Chỉ có chữ “đã họp Three Amigos” không chứng minh khả năng sử dụng hay hoàn thành chất lượng.

Sau khi xây, dùng lại các ví dụ để so kết quả thực và xem điều mới phát hiện. Khi một ví dụ không còn đúng do thay đổi được cho phép, giữ nguồn/hiệu lực và lịch sử thay vì sửa im lặng. Nếu có tác vụ đã phát sinh sai, sửa tài liệu/mã chưa đủ; cần đối soát phần ảnh hưởng và xử lý trong trách nhiệm được giao.
## 11. Bài tập thực hành

Làm các đề trước khi đọc phần tự đối chiếu tại mục 12. Các mã, kết quả quan sát và cấu hình bổ sung trong đề đều giả lập. Không có hành động triển khai/giao dịch thật được yêu cầu.

### Bài 1 — Biến phát biểu mơ hồ thành ví dụ phân biệt được

Nhóm đang viết:

1. “Phiếu từ 20 triệu chuyển giám đốc.”
2. “Có chứng từ thì được chọn cấp.”
3. “Số tiền dương là hợp lệ.”
4. “Không có mốc bắt đầu thì chờ bằng 0.”
5. “Nếu màn hình báo bổ sung, hệ thống đã chặn duyệt đúng.”

Với từng câu:

- chỉ ra phần thiếu, sai hoặc chưa rõ;
- viết một ví dụ/phản ví dụ có dữ kiện cụ thể;
- nêu kết quả có căn cứ hoặc câu hỏi cần xác nhận;
- sửa diễn đạt theo đúng phạm vi;
- nêu điều cần quan sát để kết luận, nhất là tác động ngoài giao diện.

Chọn một trường hợp có dữ liệu hợp lệ nhưng vẫn là phản ví dụ cho phát biểu sai. Giải thích vì sao phản ví dụ không đồng nghĩa dữ liệu không hợp lệ.

### Bài 2 — Chuẩn bị và điều phối buổi BA–lập trình viên–QA

Giả lập một lát tiếp nhận phiếu qua biểu mẫu và API cho cùng loại phiếu. Nguồn trả `hasAttachment`, chưa rõ có xác minh danh mục hay không. Người thiết kế muốn coi `true` là FULL. QA mới có các ca 10000000/FULL và 30000000/FULL.

Hãy:

1. Nêu mục tiêu/phạm vi buổi trao đổi và người cần tham gia ngoài ba góc nhìn nếu có.
2. Lập bản đồ ngắn gồm lát, quy tắc, ví dụ và câu hỏi mở.
3. Bổ sung ít nhất bốn ca có mục đích khác nhau, trong đó có đúng biên, thiếu chứng từ và ưu tiên tiền trước.
4. Viết một đoạn hỏi–đáp ngắn giúp làm rõ `hasAttachment` mà không tự chọn mặc định.
5. Nêu việc có thể làm tiếp độc lập, phần chưa được dùng và liên kết phải cập nhật sau quyết định.

Không dùng đồng thuận trong phòng để tự thay ngưỡng hoặc nghĩa dữ kiện chưa có nguồn.

### Bài 3 — Tách expected, actual và bằng chứng còn thiếu

Giả lập lần chạy E06 với tiền 20000000, thiếu chứng từ:

- màn hình báo “cần bổ sung”;
- trường cấp ở phản hồi rỗng;
- QA chưa xem hệ thống tác vụ;
- cơ chế tác vụ là bất đồng bộ, chưa thống nhất điều kiện quan sát hoàn tất.

Một thành viên ghi PASS cho toàn luồng. Hãy:

1. Viết expected bằng Bối cảnh – Khi – Thì, gồm hành động không được xảy ra.
2. Ghi actual và giới hạn điều đã quan sát.
3. Nêu bằng chứng/cách quan sát cần thêm trước kết luận toàn luồng, không tự đặt một số giây chung.
4. Giải thích vì sao không được chép actual làm expected và vì sao thử lỗi/chưa hoàn tất không tự là nghiệp vụ chặn đúng.

### Bài 4 — Ví dụ chuỗi và phân biệt đổi dữ kiện với sai cấp

Dùng hai ca độc lập giả lập:

- **Ca A:** P01 lần đầu tiền 12000000, thiếu chứng từ, được trả bổ sung và chưa chọn cấp. Lần gửi lại đổi tiền thành 20000000, đã xác minh đủ.
- **Ca B:** P02 tiền 20000000, đủ chứng từ, lần đầu chọn trưởng bộ phận, sau sửa giám đốc; dữ kiện và quy tắc áp dụng không đổi.

Hãy xác định kết quả chuẩn, lịch sử cần giữ và câu hỏi định danh/phiên bản cần xác nhận. Ca nào là ví dụ sai cấp lần đầu? Nêu phản ví dụ cho phát biểu “mọi lần đổi cấp đều là lỗi” và “cấp hiện tại đúng nghĩa là lần đầu đúng”.

### Bài 5 — Dùng ví dụ kiểm tra số đo

Tập giả lập 60 phiếu duy nhất tại lần tiếp nhận đang xét: 6 sai tiền bị chặn, 14 tiền hợp lệ thiếu chứng từ trả bổ sung, 40 hợp lệ đủ chứng từ. Trong 40 có 38 log cấp lần đầu: 37 đúng, 1 sai. Hai phiếu thiếu log chưa xác định cấp thực tế.

Ví dụ chờ độc lập, cùng ngày/múi giờ:

- W1 vào hàng đợi 08:00, bắt đầu xử lý 08:30.
- W2 vào 08:10, được xác nhận đang chờ tại 11:00.
- W3 vào 08:20, thiếu cả mốc bắt đầu lẫn xác nhận trạng thái.

Hãy:

1. Tính sai cấp quan sát được, độ bao phủ log và nêu mẫu số.
2. Phản bác câu “tỷ lệ toàn 40 là 2.5%, còn hai log thiếu chắc đúng”.
3. Tính những đại lượng chờ có thể báo và chỉ ra phần chưa rõ.
4. Nêu câu hỏi/việc cần làm tiếp trước kết luận toàn tập hoặc mở rộng, không tự đặt tỷ lệ sai được phép.

### Bài 6 — Phản ví dụ trong các ca độc lập

| Ca | Dữ kiện | Phát biểu cần kiểm tra |
|---|---|---|
| Hoàn tiền | đơn hàng 900000 đồng, hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng | mỗi lần nhận là một lần hoàn mới |
| Fit-Gap | hai phương án CRM; nhu cầu giả lập là chuyển yêu cầu và giữ lịch sử bàn giao | có màn hình lịch sử thì chắc đáp ứng toàn bộ nhu cầu |
| Nhà cung cấp | ba hồ sơ riêng; giả lập hai đã chứng minh đủ, một chưa chứng minh | cứ chấm cả ba, giá tốt bù điều kiện chưa chứng minh |
| API giao hàng | WB001 nhận E1, E3, E3, E2; nguồn giả lập xác nhận E1 → E2 → E3 | bản nhận sau luôn là sự kiện mới nhất, chưa thấy E2 ngay nghĩa là mất |

Với mỗi ca, viết ví dụ/phản ví dụ, kết quả mong đợi có căn cứ, câu hỏi còn mở và bằng chứng kiểm tra cần. Chỉ rõ kết luận nào chưa được phép đưa ra từ dữ kiện đang có. Không ghép hai CRM với ba hồ sơ nhà cung cấp.

## 12. Tự đối chiếu

### Bài 1

| Câu | Ví dụ/phản ví dụ và cách sửa |
|---|---|
| Từ 20 triệu chuyển giám đốc | 20000000/MISSING phải bổ sung, chưa có cấp. Câu cần thêm tiền hợp lệ và đã xác minh đủ chứng từ. |
| Có chứng từ được chọn cấp | một tệp có thể chưa đủ danh mục hoặc chưa được kiểm tra; đây là giả định cần nguồn xác nhận. Đủ nghĩa là kết quả xác minh đủ theo phạm vi, vẫn sau tiền hợp lệ. |
| Tiền dương hợp lệ | 12500000.50 dương nhưng không nguyên đồng; phải kiểm tra nguyên dương, không làm tròn. |
| Thiếu mốc chờ 0 | W2 còn mở đã xác nhận có tuổi mở, chưa có chờ đã kết thúc; thiếu mốc/trạng thái có thể là chưa rõ. |
| Màn hình bổ sung nghĩa toàn luồng chặn | tác vụ có thể đã được tạo ở phía sau; cần kiểm tra cấp, tác vụ và trạng thái theo phạm vi/cơ chế thực thi. |

Đúng 20000000/FULL là dữ liệu hợp lệ nhưng phản bác câu “đến 20 triệu vẫn trưởng bộ phận”. Phản ví dụ là quan hệ giữa trường hợp và phát biểu đang kiểm tra; nó không chỉ là ca dữ liệu sai.

Cần gắn chuẩn với nguồn, ghi kết quả và hành động không được xảy ra. Với trạng thái chưa rõ/kiểu dữ liệu chưa được quy định, giữ câu hỏi, không tự đưa một kết quả chưa xác nhận thành chuẩn.

### Bài 2

Mục tiêu là làm rõ hành vi tiếp nhận và bằng chứng đúng tiền/chứng từ/cấp qua phạm vi kênh đã chọn. Cần có ba góc nhìn; mời bên nguồn, người giữ danh mục/xác minh và vận hành khi họ nắm câu trả lời hoặc trách nhiệm liên quan.

Bản đồ có thể giữ R1 tiền nguyên dương trước, R2 thiếu chứng từ bổ sung trước cấp, R3 ngưỡng khi đủ điều kiện. Câu hỏi Q1 là nghĩa `hasAttachment`/FULL, người xác minh, thời điểm và lỗi nguồn. Ví dụ bổ sung có thể là:

- 20000000/FULL → giám đốc, làm rõ biên;
- 20000000/MISSING → bổ sung, cấp rỗng và không tạo việc duyệt;
- -100/MISSING → sai tiền trước, chưa có cấp;
- 12500000.50/FULL → không nguyên đồng, chưa có cấp;
- có tệp nhưng chưa xác minh → cần làm rõ nghĩa trạng thái, chưa tự coi FULL.

Một câu hỏi phù hợp: “Hồ sơ có tệp nhưng thiếu một tài liệu bắt buộc thì nguồn trả gì, ai đã kiểm tra và có dấu vết nào?”. Sau đó đối chiếu hợp đồng/mẫu/nguồn, ghi câu hỏi nếu thiếu. Không chỉ hỏi “mọi người đồng ý true là FULL chứ?”.

Có thể làm phần kiểm tra tiền, diễn đạt ngưỡng hoặc thử thành phần bằng dữ liệu giả theo phạm vi phù hợp. Chưa dùng ánh xạ chưa có căn cứ để chọn cấp thật. Sau quyết định, cập nhật thuật ngữ, mô hình, hợp đồng, item, ví dụ/ca, trách nhiệm và log. Nếu thu hẹp kênh, phải có quyết định và luồng chịu trách nhiệm cho hồ sơ ngoài phần mới.

### Bài 3

Expected nên nêu tiền 20000000 hợp lệ, chứng từ thiếu; khi tiếp nhận thì trả bổ sung, cấp rỗng, không tạo tác vụ duyệt cho lần đó và giữ dấu vết phù hợp. Nội dung/mã phản hồi cụ thể theo hợp đồng được xác nhận.

Actual hiện chỉ có thông báo và trường cấp rỗng tại phản hồi đã quan sát. Chưa đủ bằng chứng về tác vụ bất đồng bộ nên chưa PASS toàn luồng. Cần khóa liên kết đúng hồ sơ/lần tiếp nhận, nơi xem tác vụ/trạng thái, điều kiện xử lý hoàn tất và thời hạn/đối soát theo hợp đồng để đánh giá cả tác động tới muộn.

Không đặt một số giây tùy ý rồi coi không thấy là không có mãi mãi. Nếu lần chạy lỗi hoặc chưa hoàn tất, ghi trạng thái phù hợp, giữ bằng chứng và nguyên nhân chưa kết luận. Expected phải từ chuẩn độc lập; actual là kết quả thực, không trở thành chuẩn chỉ vì chương trình đã làm vậy.

### Bài 4

Ca A lần đầu thiếu chứng từ nên chưa có cấp. Lần gửi lại cần kiểm tra lại tiền rồi chứng từ và chọn giám đốc theo dữ kiện mới đủ điều kiện, với phiên bản áp dụng đã được xác nhận. Đây không tự là sửa một sai cấp lần đầu, vì lần trước đúng là chưa chọn cấp.

Ca B có sai cấp lần đầu trên cùng dữ kiện/quy tắc; sửa sau giúp cấp hiện tại đúng nhưng không xóa lịch sử sai. Cần giữ cấp lần đầu, cấp hiện tại, dữ kiện áp dụng, thời điểm, phiên bản và lý do thay đổi.

Để phản bác “mọi đổi cấp đều lỗi”, có thể dùng một ca bổ sung giả lập: lần đánh giá hợp lệ ban đầu 12000000/FULL chọn trưởng bộ phận; sau thay đổi dữ kiện được phép thành 20000000/FULL thì đánh giá mới chọn giám đốc. Nó khác Ca B ở dữ kiện đã thay đổi. Ca B phản bác câu “hiện tại đúng thì lần đầu đúng”.

Định danh gửi lại, liên kết lần nộp, mốc hàng đợi và quy tắc chọn phiên bản cần xác nhận. Không tự reset lịch sử, tạo hai việc ngoài ý muốn hoặc mặc định mọi hồ sơ chuyển sang bản mới nhất.

### Bài 5

Sai cấp quan sát được: `1/38 × 100% ≈ 2.63%`. Bao phủ log: `38/40 × 100% = 95%`. Chưa biết cấp thực tế của hai phiếu, nên `1/40=2.5%` không phải tỷ lệ đã xác minh của toàn tập. Nhóm sai tiền/thiếu chứng từ là các kết quả tiếp nhận riêng; không dùng 60 làm mẫu số chỉ số sai cấp này.

W1 có chờ đã kết thúc 30 phút. W2 có tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc. W3 chưa rõ, cần xác minh; không tự gán 0 hoặc tính như còn mở. Báo số ca và trạng thái cùng định nghĩa/mốc báo cáo.

Việc tiếp theo: đối soát hai log thiếu, xác minh ca sai và phần ảnh hưởng, tìm nguyên nhân, xử lý theo trách nhiệm, kiểm tra lại phần liên quan. Không tự kết luận nguồn lỗi hoặc cho phép sai vì tỷ lệ nhỏ. Chưa đủ căn cứ suy ra toàn tập đúng hoặc mọi đơn vị/kênh sẵn sàng. Độ bao phủ 95% ở đây là kết quả phép tính, không là một ngưỡng chuẩn.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | sau hai lần hợp lệ tổng hoàn 500000, còn 400000 đồng; R2 gửi lại không tạo lần hoàn thứ ba. Cần khóa ý định/trạng thái/kết quả và kiểm tra tác động thực thi không lặp. Cùng số tiền chưa đủ nhận diện; tài liệu về khóa chưa chứng minh hệ thống đã xử lý đúng. |
| Fit-Gap | chỉ hai CRM, cùng nhu cầu/tiêu chí. Màn hình có nhưng thiếu lịch sử bàn giao cần thiết là phản ví dụ giả lập cho câu đáp ứng quá rộng. Cần dữ liệu/kiểm chứng cùng chuẩn; chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng, một hành trình chưa chứng minh toàn bộ CRM. |
| Nhà cung cấp | tại lần xét giả lập chỉ hai hồ sơ đã chứng minh đủ mới vào chấm; hồ sơ chưa chứng minh bị loại trước. Giá/điểm không bù điều kiện bắt buộc. Cần nguồn, bằng chứng, người xác nhận và lịch sử xét; chưa có điểm/trọng số thì chưa xếp hai bên còn lại. |
| API giao hàng | 4 lần nhận, 3 khóa duy nhất theo vận đơn + sự kiện; E3 trùng, E2 muộn theo giả định nguồn. Không áp mù thứ tự nhận; cần ngữ nghĩa, hợp đồng, kỳ vọng/thời hạn và đối soát. Chưa thấy E2 ngay chưa đủ gọi mất; sau chuỗi E2 đã đến. Cùng khóa khác nội dung cần xử lý xung đột. Chưa chứng minh mọi nguồn/vận đơn. |

## 13. Những lỗi làm buổi trao đổi mất tác dụng

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Chỉ đọc user story rồi hỏi có đồng ý không | yêu cầu mỗi bên diễn giải một trường hợp và kết quả cụ thể |
| Chỉ đưa ca bình thường | thêm biên, dữ kiện sai, trạng thái chưa rõ, trình tự và tác động quan trọng |
| Gọi mọi dữ liệu sai là phản ví dụ | nêu phát biểu đang bị phản bác; tách ca không hợp lệ khỏi quan hệ phản bác |
| Ví dụ có quá nhiều chi tiết không liên quan | giữ yếu tố ảnh hưởng kết quả và dùng cặp so sánh có chủ đích |
| Chưa có nguồn nhưng ghi expected chắc chắn | giữ câu hỏi/giả định, người theo dõi và phần bị ảnh hưởng |
| Có tệp được tự coi đủ | làm rõ danh mục, người xác minh, trạng thái và dấu vết |
| Chỉ kiểm tra nhãn/giao diện | xem cấp, tác vụ, lỗi, trạng thái và log theo kết luận cần đưa ra |
| Thấy không có tác vụ ngay là kết luận không tạo | thống nhất điều kiện quan sát/đối soát phù hợp cơ chế bất đồng bộ |
| Chép actual thành expected | giữ chuẩn độc lập, dữ kiện/phiên bản và xử lý khác biệt có căn cứ |
| Đúng bộ ví dụ được xem là đúng mọi miền | ghi giới hạn, bổ sung theo rủi ro, hợp đồng, tổ hợp và nguồn/kênh |
| Câu hỏi không có người nhận | ghi nguồn cần, hành động, người theo dõi và điều kiện xem lại |
| Chỉ họp trước khi xây rồi không xem lại | dùng cùng ví dụ để đọc kết quả thực và cập nhật hiểu biết |

Ví dụ có ích khi giúp các bên nói về cùng dữ kiện, kết quả và bằng chứng. Phản ví dụ có ích khi chỉ rõ điều kiện bị bỏ sót hoặc cách diễn giải sai. BA giữ mối nối giữa quy tắc, câu hỏi, quyết định và kiểm tra để hiểu biết chung tiếp tục được duy trì qua lúc xây và sử dụng.
