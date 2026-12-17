# Đọc và giải thích mô hình quyết định cho chuyên gia nghiệp vụ

Một mô hình DMN chỉ có giá trị trao đổi khi chuyên gia hiểu nó đang trả lời câu hỏi gì, dùng thông tin nào và tạo ra kết quả nào. Nếu BA bắt đầu bằng tên ký hiệu, cú pháp biểu thức hoặc cấu hình engine, người đọc có thể hiểu hình thức nhưng chưa phát hiện được một điều kiện nghiệp vụ bị thiếu.

Cách giải thích hiệu quả bắt đầu từ kết quả cần kết luận, đặt nó trong phạm vi quy trình, rồi đi tới dữ liệu, logic và nguồn căn cứ. Sau đó dùng tình huống cụ thể để chuyên gia tự lần theo mô hình. Mục tiêu là làm lộ khác biệt cách hiểu và ghi nhận nội dung có thể xác nhận, không chỉ hỏi “mọi người có đồng ý sơ đồ không?”.

Bài học dùng mô hình phân luồng phiếu giả lập. Mã phần tử, đoạn trao đổi và dữ liệu thực hành là ví dụ học tập, không phải một buổi xác nhận hoặc chính sách thực tế của tổ chức.

## 1. Biết người đọc cần xác nhận điều gì

“Chuyên gia nghiệp vụ” không phải một nhóm có cùng nhu cầu và thẩm quyền. Người trực tiếp kiểm tra hồ sơ có thể giải thích thao tác; người quản lý quy tắc có thể làm rõ điều kiện; người dùng kết quả cần hiểu cấp được chọn và giới hạn sử dụng.

Trước buổi walkthrough, cần xác định:

- Câu hỏi quyết định nào đang được xem xét.
- Người tham gia có thể xác nhận phần nào và dựa vào nguồn gì.
- Mô hình là bản nháp, quy tắc mục tiêu hay phản ánh hành vi quan sát.
- Thuật ngữ, phiên bản và dữ liệu mẫu được sử dụng.
- Phần nào chưa có căn cứ hoặc nằm ngoài phạm vi.
- Kết quả mong đợi của buổi trao đổi: làm rõ nghĩa, xác nhận quy tắc hay ghi câu hỏi để quyết định tiếp.

Một người hiểu được mô hình không đồng nghĩa có thẩm quyền phê duyệt mọi quy tắc trên đó. Cần ghi phạm vi xác nhận thay vì một dòng chung “nghiệp vụ đã duyệt”.

## 2. Giải thích ngắn bốn thành phần khi cần

Không cần giảng toàn bộ DMN trước khi trao đổi nội dung. Có thể giới thiệu vừa đủ:

| Thành phần | Cách giải thích cho người đọc |
|---|---|
| Decision | Kết luận chúng ta cần tạo ra từ thông tin và logic |
| Input data | Thông tin của trường hợp được cung cấp để đánh giá |
| Business knowledge model — BKM | Logic/hàm được đóng gói để gọi sử dụng |
| Knowledge source | Căn cứ hoặc nguồn tri thức hướng dẫn logic |

Các vai trò này thuộc cấu trúc mô hình quyết định trong [đặc tả DMN của OMG](https://www.omg.org/spec/DMN/1.3/PDF#page=36).

Khi chỉ vào một đường nối, nói nó có nghĩa cần thông tin, gọi logic hay có căn cứ từ nguồn. Không gọi mọi đường là “bước tiếp theo”. Nguồn tri thức không tự thực hiện một công việc hoặc cấp quyền cho tài khoản; quan hệ căn cứ khác quan hệ tính toán/thực thi. [Hướng dẫn đọc quan hệ DMN](https://www.modernanalyst.com/Resources/Articles/tabid/115/ID/3189/categoryId/4/Integrating-BPMN-and-DMN.aspx).

Có thể dùng tên nghiệp vụ bên cạnh mã kỹ thuật, chẳng hạn “D2 — Cấp duyệt yêu cầu”. Nếu dùng `HEAD`/`DIRECTOR`, phải giải thích tương ứng trưởng bộ phận/giám đốc, tránh yêu cầu chuyên gia tự đoán mã.

## 3. Bắt đầu từ câu hỏi và đầu ra, chưa đọc ngay từng dòng

Một lời mở đầu hữu ích:

> Mô hình này chỉ xác định cấp cần nhận một lượt phiếu đã đủ điều kiện. Kết quả là trưởng bộ phận hoặc giám đốc. Nó chưa kết luận phiếu được chấp thuận, chưa chọn một tài khoản cụ thể và chưa mô tả thanh toán.

Cần trả lời được:

| Câu hỏi cho phần mở đầu | Ý nghĩa |
|---|---|
| Mô hình trả lời điều gì? | Tránh mọi người đọc một câu hỏi khác |
| Đầu ra dùng để làm gì? | Nối kết luận với hoạt động tiếp theo |
| Đầu ra không bao phủ điều gì? | Giữ ranh giới với phân công người/quyền/duyệt cuối |
| Khi nào câu hỏi được phép đặt? | Làm rõ miền áp dụng trước khi tính |
| Dựa trên căn cứ nào? | Biết đâu là quy tắc đã có và đâu là giả định |

Câu “ai duyệt?” cần được tách. Cấp có thẩm quyền, người được giao, người có quyền thao tác lúc này và người đã thực sự duyệt là những câu hỏi khác nhau. Nếu người đọc đang hiểu khác nhau, chưa nên tranh luận dòng bảng.

## 4. Đọc từ kết quả về dữ liệu và logic

Một cách đọc có thể là:

1. Chỉ vào decision kết quả và nói rõ câu hỏi/đầu ra.
2. Lần ngược các thông tin cần để tạo kết quả.
3. Giải thích kết quả nào do decision khác tạo, dữ kiện nào được cung cấp ngoài mô hình.
4. Nếu có BKM, nói logic nào được gọi và tham số lấy ở đâu.
5. Chỉ nguồn căn cứ, phiên bản và phần cần xác nhận.
6. Đi theo một ca cụ thể để kiểm tra cách hiểu.

Đọc ngược ở đây là cách giải thích phụ thuộc, không phải thứ tự quy trình hoặc thứ tự engine phải thực thi. Mô hình quyết định không thay token flow BPMN.

Không bắt người đọc xem mọi phần ở cùng độ sâu. Có thể trình bày tổng quan trước, mở bảng hoặc biểu thức khi câu hỏi nghiệp vụ cần. Tuy nhiên, không được gộp mất điều kiện quan trọng chỉ để hình ngắn hơn.

## 5. Ví dụ mô hình dùng cho walkthrough

### 5.1. Căn cứ bài tập

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, người dùng cụ thể, quyền duyệt thay hoặc tiêu chí chấp thuận cuối cùng. Không dùng buổi giải thích để tự lấp các phần này thành chính sách.

### 5.2. Các phần tử trong bản mô tả

| Mã | Thành phần | Nội dung cần giải thích |
|---|---|---|
| I1 | Input data | Số tiền của lượt, đơn vị đồng và đúng phiên bản áp dụng |
| I2 | Input data | Kết quả kiểm tra chứng từ: đủ, thiếu hoặc chưa xác minh |
| D1 | Decision | Tiền có phải số nguyên dương không? |
| D2 | Decision | Cấp yêu cầu của lượt đã có tiền hợp lệ và đủ chứng từ |
| B1, nếu tách để dùng lại | BKM | Logic chọn cấp theo ngưỡng, nhận tham số số tiền thuộc miền phù hợp |
| K1 | Knowledge source | Tập quy tắc giả lập được cung cấp, kèm giới hạn chưa có dữ kiện khác |

D1 sử dụng I1. Quy trình kiểm tra tiền trước, rồi mới kiểm tra chứng từ nếu đạt. D2 chỉ được dùng sau khi tiền hợp lệ và chứng từ đủ; nếu sử dụng B1, lời gọi truyền đúng số tiền của lượt.

I2 là kết quả kiểm tra được cung cấp. Bài chưa có danh mục để giải thích toàn bộ cách xác minh đủ/thiếu, nên chuyên gia chỉ có thể xác nhận phần ngưỡng/miền đã biết nếu chưa bổ sung nguồn danh mục.

### 5.3. Bảng ngưỡng đọc cùng miền áp dụng

| Số tiền của lượt đã hợp lệ và đủ chứng từ | Cấp yêu cầu |
|---|---|
| <20.000.000 đồng | Trưởng bộ phận |
| ≥20.000.000 đồng | Giám đốc |

Có thể giải thích:

> Hai dòng chỉ áp dụng sau khi điều kiện tiền và chứng từ đã đạt. Dòng đầu không bao gồm đúng 20 triệu. Dòng sau bao gồm mốc đó. Kết quả là cấp cần nhận việc, chưa phải quyết định chấp thuận.

Không nói “phiếu 25 triệu thì luôn giám đốc” rồi bỏ điều kiện. Với chứng từ thiếu, phải trả trước chọn cấp. Với tiền 0 hoặc không nguyên, không đi tới bảng ngưỡng như đầu vào hợp lệ.

## 6. Đọc bảng bằng một trường hợp cụ thể

### Ca đủ điều kiện dưới ngưỡng

Dữ kiện: 19.999.999 đồng, tiền nguyên dương, chứng từ đã xác minh đủ.

Cách trình bày:

1. Xác nhận nghĩa và đơn vị số tiền.
2. Chỉ ra điều kiện tiền đạt.
3. Xác nhận chứng từ đủ là dữ kiện có căn cứ, không phải mặc định.
4. So giá trị với hai dòng ngưỡng.
5. Kết luận trưởng bộ phận và nêu hoạt động phân công dùng kết quả đó.

Sau đó mời người đọc giải thích lại bằng chính dữ kiện, thay vì chỉ trả lời Có/Không.

### Ca đúng mốc

Dữ kiện: 20.000.000 đồng, hợp lệ và đủ chứng từ.

Phải đọc “từ 20 triệu”, kết quả giám đốc. Nếu có người nói trưởng bộ phận vì quen dùng “không quá 20 triệu”, ghi rõ khác biệt toán tử. Không coi đó là khác cách nói không đáng kể.

### Ca không thuộc miền

Dữ kiện: 25.000.000 đồng nhưng chứng từ thiếu.

Không lần thẳng vào dòng từ 20 triệu. Giải thích rằng điều kiện trước chưa đạt, nên nhánh quy trình là trả bổ sung trước chọn cấp. Nếu mô hình hoặc cách thực thi đang tính sẵn cấp trước đó, cần ghi phát hiện về thứ tự/miền áp dụng.

## 7. Dùng phản ví dụ để kiểm tra sự hiểu đúng

| Ca | Câu hỏi cần người đọc giải thích |
|---|---|
| Số tiền 0 | Vì sao chưa được hỏi quyết định cấp? |
| Số tiền dương không nguyên, ví dụ 1,5 đồng | Vì sao chỉ kiểm tra dương chưa đủ? |
| Đúng 20 triệu, đủ chứng từ | Dấu biên nào quyết định kết quả? |
| 25 triệu, thiếu chứng từ | Vì sao không chọn sẵn giám đốc? |
| Tiền hợp lệ, chưa xác minh chứng từ | Khác “thiếu” và “đủ” ở đâu? |
| Tiền đổi từ 19 lên 20 triệu trước thao tác | Kết quả dựa trên bản cũ còn đủ căn cứ không? |
| Cấp yêu cầu đã có nhưng chưa ánh xạ người dùng | Mô hình đã trả lời được phần nào và phần nào chưa? |

Ở ca 1,5, đây là giá trị số thập phân; chưa có quy tắc đọc chuỗi hoặc chuyển đơn vị. Với dữ liệu đổi, không dùng kết quả 19 triệu cũ cho giá trị 20 triệu mới như thể không có thay đổi; cách kiểm tra lại/phân công lại cụ thể cần được xác nhận.

Một phản ví dụ có ích khi làm rõ chỗ mô hình/cách hiểu không bao phủ. Không dùng nó để dẫn người đọc tới câu trả lời mong muốn mà không giải thích căn cứ.

Cũng không tự đặt quy tắc cho một tình huống chưa có. Nếu hỏi ai thay khi giám đốc vắng, câu trả lời hiện tại là cần chính sách/người có thẩm quyền xác nhận, không tự chọn trưởng bộ phận hoặc một tài khoản khác.

## 8. Kịch bản trao đổi mẫu

Đoạn sau là hội thoại hư cấu để luyện cách giải thích, không phải xác nhận thực tế.

**BA:** “Phần này trả lời cấp nào cần nhận lượt đủ điều kiện. Anh/chị đọc kết quả là cấp, chưa phải người dùng hoặc đã duyệt. Với đúng 20 triệu và chứng từ đủ, hai dòng cho kết quả nào?”

**Chuyên gia:** “Tôi thường đưa 20 triệu tới trưởng bộ phận.”

**BA:** “Tôi ghi đây là cách thực tế thường làm theo lời kể. Căn cứ bài tập hiện dùng từ 20 triệu là giám đốc. Chúng ta cần tách hành vi quan sát với quy tắc phải áp dụng, rồi kiểm tra nguồn và cách triển khai. Mô hình đang trình bày quy tắc mục tiêu này.”

**Chuyên gia:** “Phiếu thiếu thì vẫn biết cấp theo số tiền, tính trước có được không?”

**BA:** “Quy tắc đã cho yêu cầu trả bổ sung trước chọn cấp. Vì vậy nhánh thiếu không gọi phần chọn cấp. Nếu hệ thống hiện tính trước, đó là điểm cần ghi nhận, dù cuối cùng phiếu vẫn được trả.”

**Chuyên gia:** “Vậy tài liệu quy tắc trên hình có tự cập nhật vào hệ thống không?”

**BA:** “Nguồn trên hình ghi căn cứ. Cách cập nhật logic, phiên bản nào chạy và ai có quyền thay đổi phải được thiết kế/xác nhận riêng. Một đường nguồn tri thức không tự thực hiện việc đó.”

Kịch bản cho thấy cách giữ trung lập với lời kể mà vẫn bảo vệ căn cứ đã có. Không sửa mô hình quy tắc theo một hành vi sai chỉ để mọi nguồn trông khớp nhau.

## 9. Đọc mô hình cùng vị trí gọi trong quy trình

Có thể dùng một đoạn process ngắn để giải thích bối cảnh:

```text
Nhận lượt
  → Kiểm tra tiền trước
      Không đạt: không chọn cấp; hành vi cụ thể cần xác nhận
      Đạt: kiểm tra chứng từ
          Thiếu: trả bổ sung trước chọn cấp
          Chưa xác minh: chưa đủ căn cứ chọn cấp
          Đủ: dùng quyết định cấp
              → phân công theo cấp/cách ánh xạ được xác nhận
```

Đây là mô tả logic, chưa phải sơ đồ thực thi đầy đủ. Nó giúp chuyên gia biết decision xuất hiện ở đâu và kết quả được sử dụng như thế nào.

Nếu chỉ cho xem bảng D2, người đọc có thể nghĩ mọi lượt đều được tính cấp. Nếu chỉ cho xem BPMN, người đọc có thể không thấy mốc 20 triệu được diễn đạt cụ thể ra sao. Hai góc nhìn hỗ trợ nhau khi giữ cùng thuật ngữ, điều kiện và phiên bản.

Không dùng vị trí trái/phải hoặc trên/dưới của hộp trong DRD để khẳng định thứ tự công việc. Cần kiểm chứng việc gọi D1/D2 và nguồn I2 trong process thực tế.

## 10. Phân biệt hiểu đúng, xác nhận đúng và thực thi đúng

| Kết luận | Cần bằng chứng gì? |
|---|---|
| Người đọc hiểu mô hình | Giải thích lại đúng câu hỏi, điều kiện và ca |
| Quy tắc được xác nhận trong phạm vi | Căn cứ/nguồn và người có trách nhiệm xác nhận phù hợp |
| Mô hình diễn đạt đúng quy tắc | Đối chiếu điều kiện, miền, kết quả, ca biên và phần chưa rõ |
| Cấu hình/phần mềm thực thi đúng | Ca và dấu vết của phiên bản thực sự chạy |
| Vận hành đã sẵn sàng | Quyền, người nhận, dữ liệu, hướng dẫn, nguồn lực và ngoại lệ trong phạm vi |

Một buổi giải thích có thể đạt hiểu đúng nhưng còn câu hỏi quyền/danh mục. Điều đó cần ghi rõ, không biến thành xác nhận toàn bộ. Tương tự, ca minh họa trên giấy không chứng minh mọi đường hệ thống đều dùng cùng logic.

Có thể ghi nhận trạng thái nội dung như: đã hiểu thống nhất, đã xác nhận theo nguồn trong phạm vi, cần nguồn/người xác nhận thêm, mâu thuẫn hoặc ngoài phạm vi. Các trạng thái này là quy ước ghi biên bản đề xuất, không phải trạng thái kỹ thuật của file bài học.

## 11. Ghi câu hỏi và kết luận đủ để theo dõi

Một bản ghi walkthrough có thể gồm:

| Trường | Nội dung |
|---|---|
| Phần tử/logic | Mã decision, input, BKM hoặc nguồn liên quan |
| Ca/dữ kiện | Điều kiện cụ thể đang được trao đổi |
| Ý kiến | Cách hiểu hoặc quan sát được nêu |
| Phân loại | Vấn đề mô hình, sai thực thi, thuật ngữ, giả định hoặc thiếu căn cứ |
| Kết luận trong phạm vi | Điều đã xác nhận và căn cứ |
| Câu hỏi còn mở | Phần cần làm rõ, nguồn/người có thể xác nhận |
| Ảnh hưởng | Yêu cầu, BPMN, bảng quyết định, ca hoặc dữ liệu liên quan |
| Bước tiếp theo | Công việc và trách nhiệm thực tế cần được ánh xạ |

Ví dụ “mốc 20 triệu” cần gắn với D2/B1, ca đúng 20 triệu đủ chứng từ và kết luận giám đốc theo căn cứ bài. Không chỉ ghi “sửa ngưỡng” mà không biết sửa từ biểu thức nào, ở đâu và phiên bản nào.

Nếu thiếu người có thẩm quyền, giữ câu hỏi mở. Không coi việc không phản đối trong buổi trao đổi là đã được quyền thay chính sách hoặc bổ sung ngoại lệ.

## 12. Đọc kết quả mô hình cùng dữ liệu thực tế

Một mô hình quy tắc cho kết quả mong đợi. Log hoặc quan sát cho biết điều đã xảy ra. Cần dùng cả hai để kiểm chứng, không thay dữ liệu thực tế bằng đáp án của mô hình.

Tập giả lập sau có sáu lượt khác nhau, cùng ngày và múi giờ; mốc chốt 10:00. Số tiền có đơn vị đồng. Dữ kiện điều kiện và lần phân công đầu tiên được giả định đủ trong phạm vi; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| R01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:15 |
| R02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| R03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| R04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| R05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:35 |
| R06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của R02. Bảng chưa cho biết ai đã duyệt cuối cùng.

Có thể giải thích cho chuyên gia:

- D2 mong đợi R02 là giám đốc, nhưng thực tế lần đầu là trưởng bộ phận. Giữ sai lệch này và kiểm chứng nguyên nhân; không đổi đáp án D2 theo log.
- R03/R04 chưa thuộc miền gọi chọn cấp; đó không phải thiếu một giá trị cấp cần tự điền.
- R06 đã phân công nhưng chưa bắt đầu; đầu ra decision không tự tạo thời điểm bắt đầu.

Nếu nguồn log không đủ, cần nói rõ và đối soát trước kết luận. Không thấy event không luôn chứng minh hoạt động không xảy ra; thời điểm nhận log cũng không luôn là thời điểm nghiệp vụ.

## 13. Giải thích chỉ số đúng mẫu số và trạng thái

Định nghĩa dùng trong bài:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

R01/R02/R05/R06 là bốn lượt đủ điều kiện; R02 sai. Tỷ lệ 1/4 = 25%. R03/R04 không thuộc mẫu số này. Việc sửa R02 sau đó không xóa sai lần đầu của tập lịch sử.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

R01 chờ 15 phút, R02 20 phút ở người nhận lần đầu, R05 25 phút. Trung bình ba lần đã bắt đầu là (15+20+25)/3 = 20 phút. R06 có tuổi chờ mở 40 phút tại 10:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu.

Chưa có SLA để gọi 40 phút là vi phạm thời hạn. Chưa đo được tới khi đúng cấp bắt đầu của R02 vì thiếu mốc. Tỷ lệ phân sai không tự là tỷ lệ người đã phê duyệt trái quyền; cần dữ liệu thao tác/quyền thực tế cho câu hỏi đó.

Khi giải thích, nói rõ nhóm nào đang được tính và chỉ số trả lời câu gì. Đừng để một con số khiến chuyên gia hiểu rằng mô hình đã chứng minh điều nằm ngoài phạm vi.

## 14. Bài thực hành

### Đề bài

Chuẩn bị một phần walkthrough cho mô hình ở bài, gồm:

1. Một đoạn mở đầu nêu câu hỏi, đầu ra, phạm vi và điều chưa bao phủ.
2. Cách giải thích I1/I2, D1/D2, B1 nếu dùng và K1 bằng ngôn ngữ nghiệp vụ.
3. Cách lần theo ca dưới ngưỡng và ca đúng 20 triệu.
4. Phản hồi khi chuyên gia đề nghị chọn sẵn giám đốc cho phiếu 25 triệu thiếu chứng từ.
5. Phản hồi khi có người hỏi ai thay lúc người đúng cấp vắng mặt.
6. Một ca để người đọc tự giải thích thay vì chỉ đồng ý sơ đồ.
7. Bản ghi câu hỏi còn mở về danh mục chứng từ và ánh xạ người dùng.
8. Kết luận về dữ liệu R01–R06, có sai cấp, chờ và trường hợp còn mở.
9. Phân biệt điều đã hiểu, điều có thể xác nhận theo căn cứ bài và điều cần bằng chứng thực thi/quyền khác.

### Gợi ý tự đối chiếu

**Mở đầu và ký hiệu.** Mô hình xác định cấp cho lượt hợp lệ, đủ chứng từ, không chấp thuận cuối cùng hoặc chọn tài khoản cụ thể. I1/I2 là thông tin trường hợp; D1/D2 là kết luận; B1 là logic được gọi với tham số; K1 là căn cứ. Không đọc đường phụ thuộc như thứ tự công việc hoặc coi nguồn trên hình tự cấp quyền.

**Ca và thứ tự.** 19.999.999 đồng đủ tới trưởng bộ phận; đúng 20 triệu đủ tới giám đốc. 25 triệu thiếu phải trả trước chọn cấp. 0 hoặc số dương không nguyên không đi tới bảng ngưỡng. Với chưa xác minh hoặc người vắng, cần nguồn/chính sách còn thiếu; không tự tạo ngoại lệ.

**Cách trao đổi.** Mời người đọc giải thích vì sao ca đúng 20 triệu thuộc dòng từ ngưỡng, hoặc vì sao thiếu chứng từ không được chọn trước. Nếu lời kể/hành vi khác căn cứ, ghi hai loại thông tin và ca cần kiểm chứng, không ép chúng khớp bằng cách đổi quy tắc.

**Ghi nhận.** Danh mục chứng từ, người dùng/phạm vi quyền, duyệt thay, SLA và tiêu chí cuối chưa được cung cấp. Ghi phần cần xác nhận theo tổ chức thực tế. Hiểu mô hình không đồng nghĩa đã có thẩm quyền xác nhận toàn bộ hoặc phần mềm đang chạy đúng bản.

**Chỉ số.** Sai cấp 1/4 = 25%; chờ hoàn tất 15/20/25 phút, trung bình 20 phút; R06 tuổi chờ mở 40 phút báo riêng. Không sửa lịch sử R02 thành đúng, không tạo mốc bắt đầu ở lúc chốt. Chưa có mốc đúng cấp bắt đầu sau chuyển hoặc ai đã duyệt cuối cùng để kết luận thêm.

## 15. Kết thúc walkthrough với phạm vi xác nhận rõ

Một kết luận hữu ích có thể là:

> Trong phạm vi bài giả lập, cách hiểu thống nhất là cấp yêu cầu chỉ được xác định sau tiền hợp lệ và chứng từ đủ; đúng 20 triệu thuộc giám đốc. Các ca đã đọc cho thấy cách dùng đầu vào và bảng ngưỡng. Danh mục chứng từ, người dùng/quyền, ngoại lệ và bằng chứng phiên bản thực thi còn cần xác nhận ngoài phần đã trình bày.

Kết luận nên đi cùng phiên bản mô hình, ca đã xem, người/phạm vi xác nhận thực tế và danh sách câu hỏi còn mở. Nếu mô hình được sửa sau trao đổi, xem lại các phần bị ảnh hưởng và lưu căn cứ, không chỉ thay hình rồi coi mọi người đã đồng ý bản mới.

Đọc và giải thích DMN là giúp chuyên gia nối câu hỏi, dữ liệu, logic và kết quả trong đúng phạm vi. Khi người đọc có thể tự lần theo ca biên, chỉ ra điều còn thiếu và phân biệt quy tắc với hành vi thực tế, mô hình mới trở thành công cụ xác nhận nghiệp vụ có thể sử dụng tiếp cho đặc tả và nghiệm thu.