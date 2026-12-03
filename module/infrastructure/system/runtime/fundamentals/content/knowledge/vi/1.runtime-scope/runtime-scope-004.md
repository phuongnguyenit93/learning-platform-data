# Runtime: giai đoạn hoạt động và tập hợp dịch vụ hỗ trợ

Một chương trình có thể đã được viết, kiểm tra và đóng gói đầy đủ nhưng vẫn chưa **đang chạy**. Khi chương trình được khởi động, các chỉ thị bắt đầu được thực hiện, tài nguyên được sử dụng và chương trình tương tác với môi trường xung quanh. Ta gọi khoảng hoạt động này là **runtime**, hay **thời gian chạy**. Tuy nhiên, trong kỹ thuật phần mềm, *runtime* còn chỉ **các cơ chế và dịch vụ giúp chương trình thực thi được**.

Đây là hai cách nhìn bổ sung cho nhau: một cách nhìn theo **thời gian** (*chương trình đang ở giai đoạn nào?*), một cách nhìn theo **chức năng** (*những gì hỗ trợ chương trình vận hành?*). Khái niệm này áp dụng cho phần mềm nói chung, không gắn với một ngôn ngữ lập trình cụ thể.

## 1. Runtime như một giai đoạn hoạt động

Theo nghĩa thời gian, runtime là **giai đoạn một lần thực thi chương trình diễn ra**: từ khi hệ thống bắt đầu tạo hoặc kích hoạt ngữ cảnh thực thi, qua các hoạt động khởi tạo và xử lý, cho đến khi lần thực thi đó kết thúc. Tùy hệ thống, việc tải mã, liên kết thành phần, kiểm tra cấu hình hoặc khởi tạo bộ nhớ có thể diễn ra ngay trong giai đoạn này.

Một vòng đời đơn giản có thể biểu diễn như sau:

```text
Trước khi chạy                  RUNTIME: một lần thực thi chương trình
─────────────────┬──────────────────────────────────────────────────────┬──────────
Viết mã, kiểm tra │ Khởi động       Vận hành                Kết thúc     │ Sau khi chạy
Đóng gói, triển  │ Tạo ngữ cảnh    Xử lý dữ liệu/sự kiện   Giải phóng   │ Xem log,
khai nếu cần     │ Nạp, khởi tạo   Gọi I/O, dùng tài nguyên tài nguyên  │ phân tích
─────────────────┴──────────────────────────────────────────────────────┴──────────
```

Các mốc thực tế không phải lúc nào cũng tách bạch. Chẳng hạn, một thành phần có thể chỉ được tải khi chương trình đã xử lý một số yêu cầu; một chương trình có thể tiếp tục nhận sự kiện trong thời gian dài mà không có một bước “xử lý chính” cố định.

### Những gì diễn ra trong thời gian chạy

1. **Khởi động:** hệ thống cung cấp ngữ cảnh thực thi thích hợp; mã và dữ liệu cần thiết được chuẩn bị; cấu hình, kết nối hoặc tài nguyên ban đầu có thể được thiết lập.
2. **Vận hành:** các chỉ thị được thực hiện; trạng thái thay đổi; chương trình tính toán, phản ứng với sự kiện, đọc/ghi dữ liệu, giao tiếp với thành phần khác và xử lý lỗi phát sinh.
3. **Kết thúc:** chương trình hoặc hệ thống dừng lần thực thi; các tài nguyên cần thiết được đóng, giải phóng hoặc thu hồi. Việc dừng có thể bình thường, do lỗi, do tín hiệu bên ngoài hoặc do hệ thống cưỡng chế.

Đối với công cụ dòng lệnh, runtime có thể chỉ kéo dài trong thời gian xử lý một lệnh. Đối với máy chủ, runtime của **tiến trình máy chủ** có thể kéo dài qua hàng triệu yêu cầu. Đối với thiết bị nhúng, vòng lặp điều khiển có thể hoạt động liên tục từ lúc bật thiết bị đến khi tắt nguồn. Một ứng dụng có thể có nhiều lần thực thi đồng thời, mỗi lần có ngữ cảnh và vòng đời riêng.

### Phân biệt thời điểm phát hiện và thời điểm xảy ra lỗi

Xem xét các tình huống sau:

| Tình huống | Thời điểm điển hình | Vì sao? |
|---|---|---|
| Công cụ xây dựng không tìm thấy một tệp nguồn bắt buộc | Trước khi chạy | Quy trình chuẩn bị sản phẩm thực thi chưa hoàn tất. |
| Khởi động chương trình nhưng không có quyền mở tệp cấu hình | Runtime, ở bước khởi động | Một lần thực thi đã bắt đầu và vấp phải điều kiện của môi trường. |
| Đang xử lý yêu cầu thì kết nối mạng bị ngắt | Runtime, ở bước vận hành | Kết quả phụ thuộc trạng thái thực tế tại thời điểm thực hiện I/O. |
| Đang chạy thì hệ thống thu hồi tiến trình do vượt giới hạn bộ nhớ | Runtime | Tài nguyên không đáp ứng nhu cầu của lần thực thi. |
| Dừng ứng dụng và không hoàn tất việc ghi dữ liệu đang chờ | Runtime, ở bước kết thúc | Công việc dọn dẹp hoặc hoàn tất tác vụ bị gián đoạn. |

Không nên hiểu rằng mọi lỗi đều thuộc độc quyền một giai đoạn. Một rủi ro có thể được phát hiện trước khi chạy nếu công cụ kiểm tra đủ thông tin, nhưng cũng có thể chỉ bộc lộ khi chạy. Ranh giới “trước khi chạy” còn phụ thuộc quy trình của từng hệ thống: có chương trình được biên dịch trước, có chương trình được thông dịch, có chương trình tạo hoặc tối ưu mã ngay khi đang thực thi.

## 2. Runtime như một tập hợp dịch vụ hỗ trợ

Theo nghĩa chức năng, runtime chỉ **những cơ chế làm nền cho việc thực hiện chương trình**, để mã ứng dụng không phải tự tổ chức mọi công việc từ mức phần cứng. Các cơ chế này có thể nằm trong thư viện được liên kết, bộ thực thi hoặc máy ảo, hệ điều hành, firmware, framework hoặc chính mã ứng dụng. Không có yêu cầu rằng tất cả phải nằm trong một sản phẩm, một tiến trình hay một lớp phần mềm duy nhất.

| Nhóm cơ chế, dịch vụ | Vai trò trong quá trình thực thi | Ví dụ dễ quan sát |
|---|---|---|
| **Khởi tạo và nạp** | Thiết lập trạng thái ban đầu, chuẩn bị mã, dữ liệu và các thành phần phụ thuộc | Tải thành phần cần dùng, khởi tạo cấu hình |
| **Thực thi và điều phối** | Chuyển điều khiển giữa tác vụ, lời gọi, luồng hoặc sự kiện; thực hiện mã theo mô hình của hệ thống | Chạy tác vụ nền, xử lý hàng đợi sự kiện |
| **Quản lý bộ nhớ** | Cấp phát, truy cập, theo dõi và thu hồi vùng nhớ theo các quy tắc phù hợp | Tạo bộ đệm, giải phóng vùng nhớ khi không cần |
| **Truy cập tài nguyên và I/O** | Cung cấp giao diện làm việc với tệp, thiết bị, mạng hoặc dịch vụ hệ thống | Đọc tệp, nhận dữ liệu qua kết nối |
| **Quản lý lỗi và trạng thái** | Truyền thông tin lỗi, thực hiện đường xử lý lỗi, hỗ trợ phục hồi hoặc dừng an toàn | Phát hiện thao tác không hợp lệ, ghi nhận nguyên nhân dừng |
| **Đồng bộ và thời gian** | Hỗ trợ phối hợp công việc đồng thời hoặc theo lịch | Khóa, bộ hẹn giờ, chờ tín hiệu |
| **Quan sát và kiểm soát** | Cung cấp khả năng ghi log, theo dõi và kiểm tra các giới hạn áp dụng trong lúc chạy | Đo thời gian phản hồi, phát hiện vượt hạn mức |

Đây là **các nhóm chức năng thường gặp**, không phải danh mục bắt buộc. Chẳng hạn, tự động thu gom bộ nhớ (*garbage collection*) chỉ là **một cách** quản lý bộ nhớ; biên dịch đúng lúc chạy (*just-in-time compilation*, JIT) chỉ là **một cách** thực thi hoặc tối ưu mã. Một chương trình vẫn có runtime dù không dùng GC, JIT, máy ảo hay thậm chí không chạy trên hệ điều hành đa nhiệm.

### Ai thực sự cung cấp các dịch vụ đó?

Trong hệ thống thông dụng, chức năng hỗ trợ được phân bổ qua nhiều lớp:

```text
┌───────────────────────────────────────────────────────┐
│  Mã ứng dụng: quy tắc nghiệp vụ, xử lý yêu cầu         │
├───────────────────────────────────────────────────────┤
│  Thư viện, framework, bộ thực thi, runtime hỗ trợ      │
│  Ví dụ: vòng lặp sự kiện, cấp phát, xử lý lỗi          │
├───────────────────────────────────────────────────────┤
│  Hệ điều hành / firmware (nếu có)                      │
│  Ví dụ: quản lý tiến trình, luồng, tệp, quyền, I/O    │
├───────────────────────────────────────────────────────┤
│  Phần cứng: bộ xử lý, bộ nhớ, thiết bị                 │
└───────────────────────────────────────────────────────┘
```

Sơ đồ mô tả **trách nhiệm theo chức năng**, không phải kiến trúc cố định. Một cơ chế như cấp phát bộ nhớ có thể kết hợp mã thư viện với khả năng quản lý bộ nhớ của hệ điều hành. Cơ chế điều phối có thể do hệ điều hành thực hiện cho các luồng, hoặc do bộ thực thi tự quản lý cho các tác vụ nhẹ. Trên thiết bị chạy trực tiếp trên phần cứng (*bare metal*), firmware hoặc mã chương trình có thể đảm nhiệm nhiều công việc vốn thường do hệ điều hành cung cấp.

Điểm cần chú ý: **dịch vụ runtime không nhất thiết là “dịch vụ” chạy từ xa**. Một hàm cấp phát bộ nhớ nằm trong cùng tiến trình cũng có thể là thành phần hỗ trợ runtime. Ngược lại, cơ sở dữ liệu hay API mạng mà ứng dụng gọi đến thường là **phụ thuộc bên ngoài khi chạy**, chứ không mặc nhiên thuộc bộ runtime của ứng dụng.

## 3. Hai góc nhìn gắn với nhau như thế nào?

Hãy xét một chương trình dùng để đọc dữ liệu từ tệp, tính kết quả rồi ghi báo cáo:

```text
Khởi động chương trình
  → thiết lập ngữ cảnh thực thi
  → mở tệp đầu vào
  → cấp phát vùng nhớ để xử lý dữ liệu
  → đọc, tính toán, ghi tệp kết quả
  → đóng tệp, thu hồi tài nguyên, kết thúc
```

- Theo **góc nhìn giai đoạn**, toàn bộ chuỗi trên thuộc runtime của lần thực thi đó.
- Theo **góc nhìn dịch vụ**, việc cấp phát vùng nhớ, truy cập tệp, điều phối chỉ thị và xử lý lỗi dựa vào các cơ chế hỗ trợ hoạt động trong giai đoạn đó.

Nói cách khác, *runtime là khi chương trình đang hoạt động* và *runtime là những gì giúp nó hoạt động* là hai phát biểu có chủ đích khác nhau. Khi đọc tài liệu kỹ thuật, hãy xác định tác giả đang nói về **thời điểm thực thi** hay **bộ phận thực thi**.

Một bộ runtime có thể được **phát triển, cài đặt hoặc đóng gói trước khi ứng dụng chạy**; tên gọi “runtime” không có nghĩa mã của bộ đó chỉ tồn tại trong thời gian chạy. Điều quan trọng là **vai trò** của nó khi chương trình thực thi.

## 4. Phân biệt các thuật ngữ gần nhau

| Thuật ngữ | Trả lời câu hỏi | Quan hệ với runtime |
|---|---|---|
| **Run time / thời gian chạy** | *Khi nào chương trình đang được thực thi?* | Giai đoạn hoạt động của một lần chạy. |
| **Runtime system / bộ runtime** | *Các cơ chế nào hỗ trợ thực thi?* | Bộ phận hỗ trợ mã ứng dụng hoạt động; mức độ đầy đủ khác nhau tùy nền tảng. |
| **Runtime environment / môi trường chạy** | *Chương trình chạy trong điều kiện nào?* | Tổng hợp điều kiện và phụ thuộc liên quan: phần cứng, hệ điều hành, cấu hình, biến môi trường, thư viện, quyền truy cập, v.v. |
| **Process / tiến trình** | *Hệ điều hành quản lý một thực thể thực thi ra sao?* | Cách tổ chức phổ biến trên hệ điều hành; một chương trình có thể tạo nhiều tiến trình, còn một tiến trình có thể chứa nhiều tác vụ. |
| **Execution engine / bộ thực thi** | *Mã được diễn giải hoặc thực hiện bằng cơ chế nào?* | Có thể là thành phần của bộ runtime; không nhất thiết bằng toàn bộ runtime. |
| **Operating system / hệ điều hành** | *Ai quản lý các tài nguyên hệ thống nền tảng?* | Thường cung cấp dịch vụ được chương trình/bộ runtime sử dụng; không đồng nghĩa với runtime của một ứng dụng. |
| **Library / thư viện** | *Những chức năng nào được tái sử dụng?* | Một số thư viện cung cấp cơ chế hỗ trợ runtime; số khác phục vụ trực tiếp nghiệp vụ. |

Ví dụ, câu **“ứng dụng lỗi ở runtime”** chủ yếu nhắc đến *thời điểm xảy ra lỗi*. Câu **“thiếu runtime để mở ứng dụng”** thường nhắc đến *thành phần thực thi hoặc phụ thuộc cần cài*. Câu **“runtime environment không có quyền ghi thư mục”** mô tả *điều kiện môi trường khi chương trình chạy*. Cùng một từ có thể mang các nghĩa khác nhau tùy ngữ cảnh.

### Runtime không đồng nghĩa với một cách thực thi cụ thể

Runtime tồn tại ở nhiều mô hình:

- **Mã máy chạy trực tiếp:** bộ xử lý thực hiện chỉ thị; thư viện và hệ điều hành (nếu có) vẫn có thể hỗ trợ khởi tạo, bộ nhớ, I/O và kết thúc.
- **Chương trình được thông dịch:** bộ thông dịch đọc và thực hiện các thao tác của chương trình; vẫn cần tài nguyên và cơ chế xử lý trong lúc chạy.
- **Chương trình chạy trên máy ảo hoặc bộ thực thi:** lớp thực thi có thể quản lý mã, bộ nhớ, điều phối và kiểm tra an toàn.
- **Chương trình có tối ưu hoặc tạo mã động:** một số bước biên dịch có thể xảy ra *trong* runtime. Vì vậy, “biên dịch” và “runtime” không phải hai khoảng thời gian luôn loại trừ nhau.
- **Chương trình nhúng chạy trực tiếp trên thiết bị:** vẫn có quá trình thực thi và các cơ chế hỗ trợ, dù không có hệ điều hành hoặc bộ runtime lớn.

Một **container** thường giúp đóng gói ứng dụng cùng phụ thuộc và cô lập môi trường thực thi; bản thân container không mặc nhiên là bộ runtime của ngôn ngữ. Một **máy ảo hệ thống** có thể cung cấp phần cứng ảo và hệ điều hành khách; đó cũng là khái niệm khác với bộ runtime hỗ trợ thực thi mã. Tên các công cụ cụ thể có chữ “runtime” cần được hiểu theo tài liệu của từng công cụ.

## 5. Ba tình huống thực tế

### Tình huống A: Công cụ dòng lệnh xử lý báo cáo

Người dùng chạy một công cụ, truyền đường dẫn tệp đầu vào và chờ nhận báo cáo. Lần chạy bắt đầu khi hệ thống khởi tạo ngữ cảnh thực thi; công cụ đọc đối số, mở tệp, xử lý dữ liệu, ghi kết quả rồi thoát. Bộ nhớ, truy cập tệp và thông tin lỗi được cung cấp bởi các lớp hỗ trợ tương ứng.

Nếu đường dẫn không tồn tại, công cụ thường chỉ phát hiện khi thực sự thử mở tệp. Đó là lỗi phát sinh trong runtime. Khi công cụ thoát, runtime của **lần chạy đó** kết thúc; lần gọi sau tạo một lần chạy mới, dù cùng dùng một tệp chương trình.

### Tình huống B: Máy chủ liên tục tiếp nhận yêu cầu

Một máy chủ khởi động, tải cấu hình, mở cổng kết nối và chờ yêu cầu. Mỗi khi có yêu cầu, nó nhận dữ liệu, chuyển tác vụ cho bộ xử lý, có thể truy cập cơ sở dữ liệu rồi gửi phản hồi. Cơ chế quản lý kết nối, điều phối tác vụ, bộ nhớ và xử lý lỗi giúp nó duy trì hoạt động.

Ở đây cần phân biệt ba khoảng thời gian: **runtime của tiến trình máy chủ**, **thời gian xử lý của một yêu cầu**, và **thời gian một tác vụ nền hoạt động**. Chúng có thể chồng lấn, nhưng không đồng nhất. Một yêu cầu đã hoàn tất không có nghĩa runtime của máy chủ đã kết thúc. Khi hệ thống yêu cầu dừng, máy chủ có thể ngừng nhận yêu cầu mới, hoàn tất các tác vụ đang xử lý và đóng kết nối trước khi thoát.

### Tình huống C: Thiết bị đọc cảm biến

Một bộ điều khiển bật nguồn, thiết lập thiết bị ngoại vi rồi lặp lại việc đọc cảm biến và điều chỉnh đầu ra. Bộ hẹn giờ hoặc ngắt phần cứng có thể kích hoạt các bước xử lý; mã điều khiển tự quản lý một số vùng nhớ và trạng thái.

Dù không có máy ảo, bộ thu gom rác hoặc dịch vụ mạng, thiết bị vẫn có runtime theo **nghĩa giai đoạn**; mã khởi động, bộ xử lý ngắt và cơ chế truy cập thiết bị có thể đóng vai trò **dịch vụ hỗ trợ** theo nghĩa chức năng. Đây là ví dụ cho thấy runtime là khái niệm rộng hơn bất kỳ nền tảng lập trình nào.

## 6. Tại sao phân biệt hai nghĩa này quan trọng?

**Khi phân tích lỗi:** trước tiên xác định lỗi xảy ra ở bước chuẩn bị, khởi động, vận hành hay kết thúc. Sau đó xác định cơ chế liên quan: thiếu tài nguyên, quyền truy cập, cấu hình, đồng bộ, I/O hay xử lý lỗi. Cách nhìn theo thời gian giúp khoanh vùng tình huống; cách nhìn theo dịch vụ giúp tìm nguyên nhân kỹ thuật.

**Khi thiết kế và vận hành:** ứng dụng cần dự kiến vòng đời của tài nguyên: cấp phát lúc nào, sử dụng trong bao lâu, đóng khi nào, ứng xử thế nào nếu khởi động thất bại hoặc bị yêu cầu dừng. Với ứng dụng sống lâu, cần tính đến việc tiêu thụ bộ nhớ tăng dần, tác vụ bị kẹt, kết nối mất hiệu lực và khả năng quan sát hoạt động.

**Khi triển khai sang môi trường khác:** cùng một chương trình có thể hành xử khác khi thiếu thư viện, sai cấu hình, không được cấp quyền, giới hạn tài nguyên thấp hoặc phiên bản thành phần thực thi không tương thích. Đây là vấn đề của **môi trường và các dịch vụ hỗ trợ khi chạy**, dù mã nguồn ứng dụng không thay đổi.

**Khi so sánh nền tảng:** một số nền tảng có bộ runtime cung cấp nhiều khả năng sẵn có; số khác dựa nhiều hơn vào thư viện, hệ điều hành hoặc mã do ứng dụng tự triển khai. Có nhiều hay ít thành phần hỗ trợ không quyết định một hệ thống có “runtime” hay không; điều khác nhau là **trách nhiệm được phân bổ ở đâu**.

## 7. Câu hỏi tự kiểm tra

1. Một chương trình đã đóng gói nhưng chưa từng được mở: nó đã trải qua runtime của một lần thực thi hay chưa? **Chưa**; sản phẩm đã được chuẩn bị nhưng chưa có lần chạy tương ứng.
2. Ứng dụng đang chạy thì không thể ghi tệp vì thiếu quyền: “runtime” đang được dùng theo nghĩa nào? **Giai đoạn**, khi nói về thời điểm phát sinh lỗi; nguyên nhân liên quan **môi trường chạy** và cơ chế kiểm soát truy cập.
3. Một máy chủ dùng cơ chế cấp phát bộ nhớ do thư viện và hệ điều hành phối hợp cung cấp: có bắt buộc phải có một chương trình riêng tên “Runtime” không? **Không**; các dịch vụ hỗ trợ có thể phân tán qua nhiều lớp.
4. Một bộ điều khiển không có hệ điều hành vẫn đang thực hiện vòng lặp xử lý: có runtime không? **Có**, vì vẫn có quá trình thực thi; cơ chế hỗ trợ có thể rất nhỏ và do firmware hoặc chính chương trình cung cấp.
5. Tại sao xử lý xong một yêu cầu HTTP không đồng nghĩa với kết thúc runtime? **Vì** runtime của tiến trình máy chủ có thể tiếp tục tiếp nhận và xử lý các yêu cầu khác.

**Ghi nhớ:** Khi gặp từ *runtime*, hãy hỏi **“đang nói về thời gian chương trình hoạt động, hay về các thành phần giúp nó hoạt động?”**. Phân biệt hai nghĩa này là nền tảng để hiểu vòng đời chương trình, môi trường thực thi, quản lý tài nguyên và hành vi của phần mềm trong thực tế.
