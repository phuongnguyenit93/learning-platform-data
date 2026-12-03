# Phân biệt thời điểm biên dịch, nạp mã và thực thi

## 1. Vì sao cần tách ba thời điểm?

Khi nói một chương trình «chạy», ta thường gộp nhiều công việc khác nhau: chuyển đổi mã nguồn, chuẩn bị mã để sử dụng và thực sự thực hiện các hành vi của chương trình. Ba công việc thường được gọi là **biên dịch (compilation)**, **nạp mã (loading)** và **thực thi (execution)**. Phân biệt chúng giúp trả lời các câu hỏi thực tế:

- Vì sao một chương trình biên dịch thành công nhưng không khởi động được?
- Vì sao lỗi chỉ xuất hiện khi người dùng mở một tính năng, mặc dù ứng dụng đã chạy từ lâu?
- Vì sao một hệ thống vẫn có thể biên dịch thêm mã sau khi chương trình đã bắt đầu chạy?
- Vì sao việc một tệp mã đã được đọc vào bộ nhớ chưa có nghĩa là các lệnh trong đó đã được thực hiện?

Đây là nội dung thuộc chương **Phạm vi runtime** của học phần **RUNTIME_FUNDAMENTALS** — tìm hiểu *runtime độc lập với ngôn ngữ lập trình*. «Runtime» trong bài chỉ giai đoạn hoạt động và những cơ chế hỗ trợ một **chương trình/phần mềm nói chung**, không ngầm chỉ một runtime riêng như Java Runtime, .NET Runtime hay runtime của JavaScript.

**Ý chính:** ba khái niệm mô tả **loại công việc** đang được thực hiện; chúng không bắt buộc tạo thành ba khoảng thời gian tách biệt, xảy ra đúng một lần và luôn theo thứ tự cứng nhắc.

## 2. Định nghĩa và đầu ra của từng giai đoạn

| Khái niệm | Mục đích | Đầu vào thường gặp | Kết quả thường gặp | Ai có thể đảm nhiệm? |
| --- | --- | --- | --- | --- |
| **Biên dịch** (*compile*) | Chuyển một biểu diễn chương trình sang biểu diễn khác phù hợp hơn cho thực thi; thường kèm phân tích và kiểm tra | Mã nguồn, mã trung gian, bytecode | Mã máy, mã đối tượng, bytecode hoặc biểu diễn đã tối ưu | Trình biên dịch trước khi phát hành, trình biên dịch ngay trong hệ thống đang chạy (JIT) |
| **Nạp mã** (*load*) | Đưa mã và các thành phần cần thiết vào một ngữ cảnh có thể sử dụng khi thực thi | Tệp thực thi, thư viện, module, bytecode, mã nguồn hoặc mã sinh động | Mã/biểu diễn được ánh xạ hoặc đăng ký trong tiến trình, máy ảo hay bộ thông dịch; có thể kèm liên kết phụ thuộc | Bộ nạp của hệ điều hành, bộ nạp module/thư viện, máy ảo, trình thông dịch |
| **Thực thi** (*execute*) | Thực hiện ngữ nghĩa của chương trình, làm thay đổi trạng thái hoặc tạo tác động quan sát được | Mã/biểu diễn đã có thể truy cập và trạng thái chạy | Tính toán, thay đổi bộ nhớ, gọi hệ thống, đọc/ghi dữ liệu, phản hồi yêu cầu… | CPU thực hiện mã máy; máy ảo/bộ thông dịch triển khai ngữ nghĩa của mã trung gian hoặc mã nguồn |

### 2.1. Biên dịch: biến đổi biểu diễn của chương trình

Một trình biên dịch có thể đọc mã nguồn, phân tích cú pháp và ngữ nghĩa, tối ưu rồi sinh một dạng mã khác. Dạng đích **không nhất thiết là mã máy**: nhiều hệ thống tạo bytecode hoặc biểu diễn trung gian để được xử lý tiếp.

Biên dịch có thể diễn ra ở những thời điểm khác nhau:

- **Ahead-of-time (AOT):** biên dịch trước khi một lần chạy cụ thể bắt đầu, thường trong quá trình build hoặc cài đặt.
- **Just-in-time (JIT):** biên dịch một phần mã khi chương trình đã khởi động, thường dựa trên nhu cầu sử dụng hoặc thông tin thu thập trong lúc chạy.
- **Biên dịch động:** ứng dụng tạo/nhận đoạn mã mới và yêu cầu biên dịch ngay khi đang hoạt động.

Một chương trình có thể dùng nhiều cách trong cùng vòng đời: mã được AOT một phần, phần khác được thông dịch, rồi những đoạn thường dùng được JIT. Vì vậy, «lỗi biên dịch» nói về **hoạt động biên dịch đang thất bại**, không mặc định nói rằng lỗi luôn xuất hiện trước khi ứng dụng được chạy.

### 2.2. Nạp mã: chuẩn bị mã trong môi trường thực thi

Khi nạp một tệp thực thi hoặc module, hệ thống có thể:

1. Đọc định dạng và thông tin cần thiết của mã.
2. Ánh xạ hoặc bố trí các vùng mã/dữ liệu trong không gian địa chỉ, hoặc tạo đối tượng biểu diễn module bên trong máy ảo.
3. Tìm các thư viện/phụ thuộc cần thiết; kiểm tra tính tương thích và phân giải tham chiếu ở thời điểm thích hợp.
4. Thực hiện kiểm tra, relocation, thiết lập quyền truy cập bộ nhớ hoặc bước khởi tạo theo cơ chế của nền tảng.
5. Chuẩn bị điểm vào hay bảng hàm để mã có thể được gọi.

Đây là các **khả năng**, không phải danh sách bước bắt buộc của mọi bộ nạp. Chẳng hạn, một trình thông dịch có thể nạp văn bản mã nguồn hoặc cấu trúc cú pháp; máy ảo có thể nạp bytecode; hệ điều hành có thể ánh xạ các đoạn của tệp thực thi vào bộ nhớ. Không phải mọi byte dữ liệu của tệp đều phải được chép vào RAM ngay lập tức: ánh xạ tệp và cơ chế nạp theo nhu cầu có thể khiến trang bộ nhớ chỉ được đưa vào RAM khi được truy cập.

**Nạp mã không đồng nghĩa thực thi mã.** Một plugin có thể đã được nạp và sẵn sàng được gọi nhưng chưa có hàm nghiệp vụ nào của nó được chạy. Tuy nhiên, một số cơ chế nạp **có thể kích hoạt mã khởi tạo** như hàm khởi tạo module hoặc constructor; tại điểm đó, hoạt động nạp và thực thi đã giao nhau.

### 2.3. Thực thi: thực hiện hành vi của chương trình

Thực thi xảy ra khi hệ thống thực hiện các thao tác mà chương trình quy định: tính toán, cập nhật trạng thái, truy cập tệp, gửi dữ liệu, tạo luồng, xử lý sự kiện… Trong mã native, CPU thực hiện chỉ thị máy; trong một máy ảo hoặc bộ thông dịch, chương trình điều khiển của máy ảo/thông dịch thực hiện ngữ nghĩa của biểu diễn được nạp. Dù theo cách nào, phần cứng vẫn thực thi các chỉ thị máy của một thành phần nào đó.

Một tiến trình đang tồn tại không nhất thiết **liên tục dùng CPU**. Nó có thể đang chờ I/O, chờ sự kiện hoặc bị bộ lập lịch tạm dừng. Tình trạng chờ vẫn thuộc vòng đời chạy của tiến trình, dù không có chỉ thị ứng dụng nào được CPU thực hiện tại đúng khoảnh khắc ấy.

## 3. Dòng thời gian điển hình và các biến thể

Trong một chương trình native được biên dịch trước, luồng quen thuộc là:

```text
Mã nguồn --[biên dịch]--> mã đối tượng --[liên kết/build]--> tệp thực thi
                                                         |
                                                  [khởi chạy]
                                                         v
                                             hệ điều hành nạp mã
                                                         |
                                              điểm vào chương trình
                                                         v
                                                   thực thi
```

**Liên kết (linking)** thường kết hợp các phần mã và xử lý tham chiếu giữa chúng. Nó liên quan mật thiết nhưng **không đồng nghĩa** với nạp mã. Liên kết có thể thực hiện khi build, khi nạp thư viện động, hoặc trì hoãn đến lúc một ký hiệu được sử dụng, tùy nền tảng.

Ba luồng triển khai khái quát:

```mermaid
flowchart TD
    S["Mã nguồn / thành phần chương trình"] --> D{"Cách triển khai"}
    D -->|"Biên dịch trước"| A["AOT tạo tệp thực thi hoặc mã trung gian"]
    A --> LA["Nạp mã đã tạo"]
    LA --> EA["Thực thi"]
    D -->|"Qua máy ảo"| B["Tạo/nhận bytecode"]
    B --> LB["Máy ảo nạp và kiểm tra bytecode"]
    LB --> EB["Thông dịch hoặc thực thi qua máy ảo"]
    EB -->|"Có nhu cầu tối ưu"| J["JIT biên dịch một phần mã"]
    J --> IJ["Đưa mã được sinh ra vào sử dụng"]
    IJ --> EB
    D -->|"Thông dịch mã nguồn"| LS["Đọc/nạp mã nguồn hoặc biểu diễn nội bộ"]
    LS --> ES["Phân tích và thực hiện các lệnh"]
```

Sơ đồ chỉ minh họa các *khả năng*. Hệ thống thông dịch vẫn có thể phân tích/biên dịch mã nguồn thành biểu diễn nội bộ trước khi thi hành; hệ thống dùng bytecode có thể không JIT; nhiều nền tảng nạp thêm mã sau khi đã bắt đầu thực thi.

### Một mốc thời gian không đồng nghĩa một giai đoạn

Xét chương trình đang chạy nhận yêu cầu kích hoạt một tiện ích:

```text
t0  Build ứng dụng chính:        [biên dịch trước]
t1  Người dùng mở ứng dụng:      [nạp chương trình chính] -> [thực thi]
t2  Người dùng bật tiện ích:                       [nạp plugin]
t3  Gọi chức năng của plugin:                     [thực thi plugin]
t4  Một đoạn mã được dùng nhiều:                  [JIT] -> [thực thi mã JIT]
```

Ở `t2`, chương trình chính đã thực thi một thời gian nhưng vẫn xảy ra một lần **nạp mã mới**. Ở `t4`, biên dịch phát sinh **trong runtime của ứng dụng**. Điều đó không mâu thuẫn với định nghĩa ba giai đoạn.

## 4. Phân tích cùng một hành vi theo ba hệ thống

Giả sử yêu cầu nghiệp vụ đơn giản là: khi nhận một yêu cầu hợp lệ, tính tổng hai số rồi trả kết quả. Ta có thể triển khai cùng hành vi đó theo nhiều cơ chế.

| Kiểu hệ thống | Trước khi lần chạy bắt đầu | Khi khởi động/nạp thành phần | Trong lúc xử lý yêu cầu |
| --- | --- | --- | --- |
| **Ứng dụng native AOT** | Biên dịch mã nguồn thành mã máy, liên kết thành tệp thực thi | Bộ nạp chuẩn bị image tiến trình và các thư viện cần thiết | CPU thực hiện mã máy của hàm tính tổng |
| **Ứng dụng dùng bytecode/máy ảo** | Có thể biên dịch trước thành bytecode | Máy ảo nạp các lớp/module, kiểm tra và phân giải tùy cơ chế | Máy ảo thông dịch bytecode; có thể JIT đoạn thường dùng rồi cho CPU chạy mã máy sinh ra |
| **Ứng dụng thông dịch** | Có thể không có bước build độc lập | Bộ thông dịch đọc/nạp mã nguồn hoặc dạng đã lưu | Phân tích/biên dịch nội bộ nếu cần rồi thực hiện ngữ nghĩa của mã |

Không có dòng nào được dùng để định nghĩa một ngôn ngữ cụ thể; chúng mô tả **chiến lược thực thi**. Cùng một ngôn ngữ hoặc hệ sinh thái cũng có thể có nhiều chiến lược khác nhau.

Ví dụ pseudocode dưới đây chỉ mô tả sự phân chia trách nhiệm, **không phải lệnh shell hay API thật**:

```text
// Hoạt động trước lần chạy của chương trình đích (nếu dùng AOT):
artifact = compile(source_code)

// Hoạt động khi tạo ngữ cảnh thực thi:
running_context = load(artifact, dependencies)

// Hoạt động khi bắt đầu/tiếp tục xử lý:
result = execute(running_context, input = [2, 3])
// Kết quả nghiệp vụ: 5
```

Điều đáng chú ý là chính công cụ `compile` trong ví dụ cũng là một chương trình *đang chạy* trên máy build. Khi phân biệt compile time và runtime, phải xác định rõ ta nói về **chương trình đích** hay **trình biên dịch**. «Biên dịch trước khi chạy» là trước khi *lần chạy của chương trình đích* bắt đầu, không phải lúc máy tính không có tiến trình nào hoạt động.

## 5. Lỗi xảy ra ở thời điểm nào?

Một cách hữu ích để phân biệt ba hoạt động là hỏi: **hệ thống đã đi đến bước nào trước khi lỗi xuất hiện?**

| Thời điểm lỗi | Ví dụ điển hình | Hệ quả thường thấy | Hướng kiểm tra ban đầu |
| --- | --- | --- | --- |
| **Khi biên dịch** | Cú pháp không hợp lệ; kiểm tra kiểu tĩnh thất bại; trình biên dịch không thể sinh mã | Không tạo được artifact hợp lệ hoặc không biên dịch được một đoạn mã động | Xem chẩn đoán trình biên dịch, phiên bản công cụ, cấu hình build và mã nguồn |
| **Khi nạp** | Thiếu thư viện/module; sai định dạng hoặc kiến trúc binary; không phân giải được ký hiệu bắt buộc | Tiến trình không khởi động, hoặc một tính năng không nạp được | Kiểm tra artifact, phụ thuộc, kiến trúc, đường dẫn tìm kiếm, quyền và môi trường |
| **Khi thực thi** | Chia cho 0 theo quy tắc nền tảng; truy cập bộ nhớ không hợp lệ; ngoại lệ không được xử lý; I/O thất bại | Chức năng thất bại, tiến trình có thể dừng hoặc xử lý lỗi | Xem log/stack trace, dữ liệu đầu vào, trạng thái tiến trình, tài nguyên và quyền truy cập |

Phân loại theo **cơ chế thực sự đang thất bại**, không chỉ theo tên thông báo lỗi:

- Lỗi cú pháp có thể xuất hiện khi người dùng kích hoạt tính năng sinh/chạy mã động: khi đó hệ thống **biên dịch hoặc phân tích mã ở runtime**.
- Lỗi thiếu thư viện có thể xuất hiện sau nhiều giờ ứng dụng hoạt động nếu thư viện chỉ được **nạp theo nhu cầu**.
- Kiểm tra kiểu, phân giải tên và xác minh mã có thể thực hiện tại các thời điểm khác nhau ở những nền tảng khác nhau.
- Lỗi được báo «lúc khởi động» chưa đủ để kết luận là lỗi nạp. Một đoạn **mã khởi tạo đang thực thi** có thể đã gây lỗi.

### Tình huống chẩn đoán

Ứng dụng đã build thành công. Khi mở, hệ thống báo «không tìm thấy thư viện phụ thuộc X» và không tới màn hình chính. Khả năng đầu tiên cần kiểm tra là **nạp mã/phụ thuộc**, vì tạo ra tệp thực thi thành công không đảm bảo môi trường nơi chạy có đủ thành phần.

Một trường hợp khác: ứng dụng mở được, nhưng khi bấm «Xuất báo cáo», lỗi chỉ xuất hiện lần đầu. Có thể thao tác này gọi vào mã có sẵn rồi thất bại **khi thực thi**; cũng có thể thao tác yêu cầu **nạp thêm plugin** và thất bại khi tìm thư viện. Cần xem dấu vết thực tế để xác định thay vì suy luận chỉ từ thời điểm người dùng thấy lỗi.

## 6. Biên giới giữa ba hoạt động không luôn sắc nét

### 6.1. Nạp thư viện động trong khi chương trình đang chạy

Một ứng dụng có thể nạp thành phần tùy chọn khi cần:

1. Chương trình chính đang thực thi, nhận yêu cầu mở tính năng.
2. Bộ nạp tìm và chuẩn bị thư viện/plugin.
3. Bộ nạp có thể phân giải ký hiệu, kiểm tra tương thích và chạy mã khởi tạo.
4. Chương trình chính gọi chức năng trong thư viện.

Như vậy cùng một cửa sổ thời gian có thể chứa **thực thi của chương trình chính**, **nạp mã mới** và **thực thi mã khởi tạo của mã mới**. Bước 3 đặc biệt cho thấy không thể áp dụng quy tắc «cứ đang nạp là không có mã nào chạy».

### 6.2. JIT biên dịch trong lúc chạy

Với JIT, chương trình có thể ban đầu thực thi thông qua máy ảo/bộ thông dịch. Sau khi quan sát một đoạn mã được sử dụng nhiều, hệ thống biên dịch đoạn đó thành mã máy và chuyển sang thực thi phiên bản mới. Một số hệ thống còn biên dịch lại hoặc quay về đường thực thi trước đó khi giả định tối ưu không còn đúng.

Điều này cho thấy **compile time** có thể là một tập con của **runtime** xét theo thời gian đồng hồ. Tên giai đoạn chỉ công việc đang làm, không khẳng định toàn ứng dụng chưa chạy.

### 6.3. Nạp vào bộ nhớ khác với thực sự sử dụng

Một tệp thực thi có thể được ánh xạ vào không gian địa chỉ, nhưng hệ điều hành chỉ đưa những trang cần thiết vào RAM khi được truy cập. Tương tự, một module có thể được đăng ký nhưng hàm trong module chưa từng được gọi. Vì thế cần tách ba sự kiện:

- **Mã có sẵn/được nạp vào ngữ cảnh thực thi.**
- **Dữ liệu hoặc trang mã thực sự hiện diện trong bộ nhớ vật lý tại một thời điểm.**
- **Một chỉ thị hay hành vi của mã được thực thi.**

Chúng có liên quan nhưng không đồng nhất.

### 6.4. Startup, khởi tạo và runtime

«Khởi động chương trình» thường bao gồm nhiều việc hơn là nạp binary: tạo tiến trình, chuẩn bị bộ nhớ, nạp thư viện, thiết lập runtime support, chạy mã khởi tạo, rồi chuyển tới điểm vào nghiệp vụ. Một số bước nằm trong loader, một số là **thực thi** các đoạn mã của thư viện hoặc chương trình. Do đó, *startup time* là một **khoảng thời gian quan sát được**, còn compilation/loading/execution là **loại hoạt động** trong hoặc ngoài khoảng thời gian đó.

## 7. Những nhận định dễ nhầm

| Nhận định | Đánh giá | Cách hiểu chính xác |
| --- | --- | --- |
| «Biên dịch lúc nào cũng xảy ra trước khi ứng dụng chạy.» | **Sai nếu nói chung.** | AOT xảy ra trước; JIT và biên dịch động có thể xảy ra khi ứng dụng đang chạy. |
| «Biên dịch là biến mã nguồn trực tiếp thành mã máy.» | **Chưa đầy đủ.** | Đích có thể là bytecode, mã trung gian hoặc biểu diễn khác. |
| «Build thành công thì chương trình chắc chắn khởi động được.» | **Sai.** | Nạp vẫn có thể lỗi vì phụ thuộc, định dạng, quyền, kiến trúc hoặc môi trường. |
| «Nạp một module nghĩa là mọi hàm trong module đã được gọi.» | **Sai.** | Nạp chỉ làm mã sẵn sàng; một số mã khởi tạo có thể chạy, các hàm khác có thể chưa chạy. |
| «Khi chạy chương trình thì không còn hoạt động biên dịch hay nạp mã.» | **Sai.** | JIT và nạp thư viện/module theo nhu cầu có thể xảy ra trong lúc chạy. |
| «Thông dịch nghĩa là không hề có bước biên dịch.» | **Sai nếu khẳng định tuyệt đối.** | Bộ thông dịch có thể tạo AST/bytecode hoặc biên dịch nội bộ trước khi thực hiện lệnh. |
| «Cứ lỗi xuất hiện lúc khởi động là lỗi nạp.» | **Sai.** | Mã khởi tạo có thể đang thực thi và phát sinh lỗi runtime. |
| «Runtime chỉ là đoạn CPU đang chạy chỉ thị của ứng dụng.» | **Quá hẹp.** | Vòng đời runtime còn gồm chờ đợi, xử lý sự kiện và các cơ chế hỗ trợ như quản lý bộ nhớ, lịch luồng, nạp động… |

## 8. Cách tự xác định một sự kiện thuộc giai đoạn nào

Khi đọc tài liệu kỹ thuật hay điều tra lỗi, hãy bắt đầu bằng **hành động** thay vì tên sản phẩm:

1. **Có đang chuyển đổi một biểu diễn mã sang biểu diễn khác?** Nếu có, đó là hoạt động *biên dịch* (hoặc một bước thuộc pipeline biên dịch).
2. **Có đang chuẩn bị một thành phần mã để sử dụng trong tiến trình/máy ảo?** Nếu có, đó là hoạt động *nạp mã*. Kiểm tra xem có kèm chạy mã khởi tạo hay không.
3. **Có đang thực hiện hành vi do chương trình quy định?** Nếu có, đó là *thực thi*, kể cả khi hành vi ấy là gọi trình nạp hoặc kích hoạt trình biên dịch JIT.
4. **Có nhiều câu trả lời «có»?** Hãy mô tả từng hoạt động và thứ tự thật sự xảy ra; không ép cả tình huống vào một nhãn duy nhất.

Một câu mô tả tốt thường có dạng: «Ứng dụng chính **đang thực thi**, sau đó yêu cầu **nạp** một module; trong bước nạp, bộ khởi tạo của module **được thực thi**». Cách diễn đạt này làm rõ nguyên nhân và vị trí lỗi hơn câu chung chung «lỗi runtime».

## 9. Tự kiểm tra

**Câu 1.** Một ứng dụng đã phát hành và mở được bình thường. Khi người dùng lần đầu bật chức năng mở rộng, hệ thống báo không thể tìm thấy plugin. Hoạt động nào cần xem đầu tiên?

**Câu 2.** Một máy ảo bắt đầu bằng thông dịch mã trung gian rồi biên dịch hàm thường dùng thành mã máy. Có đúng là «chương trình phải dừng runtime rồi mới bước vào compile time» không?

**Câu 3.** Một thư viện đã có mặt trong không gian địa chỉ nhưng hàm nghiệp vụ của nó chưa được gọi. Có thể kết luận hàm đó đã thực thi không?

**Câu 4.** Một chương trình được biên dịch AOT thành công. Khi khởi động, hàm khởi tạo của module truy cập một tài nguyên không có quyền và thất bại. Đây chắc chắn là lỗi biên dịch hay nạp mã?

### Gợi ý đáp án

1. **Nạp mã theo nhu cầu**, đặc biệt khâu tìm kiếm/chuẩn bị plugin và phụ thuộc; xác minh bằng thông báo lỗi và log.
2. **Không.** JIT là hoạt động biên dịch xảy ra trong giai đoạn chương trình đang chạy.
3. **Không.** Mã đã được nạp không đảm bảo hàm đó đã được thực thi.
4. **Không.** Nếu hàm khởi tạo đã chạy rồi phát sinh lỗi truy cập tài nguyên, đó là thất bại **trong thực thi mã khởi tạo**, dù người dùng quan sát lỗi ở lúc startup.

## 10. Ghi nhớ để học các chủ đề runtime tiếp theo

- **Biên dịch** trả lời: «Mã được chuyển đổi thành dạng nào, bằng cơ chế nào?»
- **Nạp mã** trả lời: «Mã và các phụ thuộc được chuẩn bị trong ngữ cảnh thực thi như thế nào?»
- **Thực thi** trả lời: «Hành vi của chương trình được thực hiện như thế nào?»

Đối với runtime của **chương trình và phần mềm nói chung**, hãy phân biệt **bản chất hoạt động** với **thời điểm quan sát**. Biên dịch có thể xảy ra trước hoặc trong khi chạy; nạp có thể xảy ra lúc khởi động hoặc lúc cần một module; thực thi có thể bắt đầu trong khâu khởi tạo. Sự tách bạch này là nền tảng để hiểu vòng đời tiến trình, máy ảo, trình nạp, JIT, quản lý bộ nhớ và chẩn đoán lỗi ở những bài tiếp theo.
