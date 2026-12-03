# Tháo ngăn xếp khi xử lý lỗi hoặc thoát khỏi luồng điều khiển

Khi một chương trình gọi hàm lồng nhau, mỗi lời gọi thường tạo ra một **khung thực thi** (*stack frame*) để lưu thông tin cần thiết như điểm quay về, dữ liệu cục bộ và trạng thái của lời gọi. Khi một hàm kết thúc bình thường, khung của nó được thu hồi và quyền điều khiển trở về nơi đã gọi. Nhưng khi một lỗi được truyền lên qua nhiều hàm, hệ thống có thể phải rời khỏi nhiều khung liên tiếp, đồng thời thực hiện các bước dọn dẹp cần thiết. Quá trình đó thường được gọi là **tháo ngăn xếp** (*stack unwinding*).

Tháo ngăn xếp là một phần quan trọng của điều khiển thực thi và runtime. Nó liên quan đến việc khôi phục trạng thái gọi hàm, giải phóng tài nguyên, chạy các thao tác dọn dẹp và tìm nơi có thể xử lý lỗi. Cơ chế cụ thể tùy môi trường: có runtime hỗ trợ ngoại lệ, có môi trường dùng mã trạng thái trả về, có hệ thống dùng cơ chế hủy tác vụ hoặc chuyển điều khiển không cục bộ.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, **độc lập với một ngôn ngữ lập trình cụ thể**. Tên cú pháp và quy ước khác nhau, nhưng các câu hỏi cốt lõi giống nhau: khung nào phải rời đi, trạng thái nào cần khôi phục, tài nguyên nào phải dọn dẹp và lỗi sẽ được chuyển đến đâu?

## 1. Ngăn xếp lời gọi và khung thực thi

### 1.1. Vì sao chương trình cần stack?

Một chương trình thường gọi hàm hoặc thủ tục khác để chia công việc thành các phần nhỏ. Khi một hàm gọi hàm khác, hệ thống cần nhớ **sau khi hàm được gọi hoàn tất thì tiếp tục từ đâu** và giữ những trạng thái cần thiết cho từng lời gọi.

**Call stack** (ngăn xếp lời gọi) thường lưu các khung thực thi theo nguyên tắc vào sau, ra trước (LIFO). Khung được tạo gần nhất thường được xử lý và thu hồi trước.

~~~text
main()
  └─ xử_lý_yêu_cầu()
       └─ đọc_dữ_liệu()
            └─ giải_mã_bản_tin()

Call stack (đỉnh ở trên, minh họa)
┌──────────────────────────────┐
│ Frame giải_mã_bản_tin()      │ ← lời gọi đang hoạt động
├──────────────────────────────┤
│ Frame đọc_dữ_liệu()          │
├──────────────────────────────┤
│ Frame xử_lý_yêu_cầu()        │
├──────────────────────────────┤
│ Frame main()                 │
└──────────────────────────────┘
~~~

Một stack frame có thể chứa:

- Địa chỉ hoặc vị trí quay về sau lời gọi.
- Tham số, dữ liệu cục bộ hoặc tham chiếu đến dữ liệu đó.
- Thanh ghi cần lưu và khôi phục theo quy ước gọi.
- Thông tin phục vụ xử lý ngoại lệ, gỡ lỗi hoặc tháo ngăn xếp.
- Vùng tạm và thông tin điều khiển khác tùy kiến trúc.

Không phải mọi giá trị đều bắt buộc nằm trong stack. Trình biên dịch hoặc bộ thực thi có thể giữ giá trị trong thanh ghi, tối ưu bỏ khung, gộp lời gọi hoặc lưu một phần trạng thái ở nơi khác. Stack frame là mô hình hữu ích để hiểu luồng điều khiển, không phải sơ đồ vật lý bất biến.

### 1.2. Khi một lời gọi kết thúc bình thường

Khi một hàm trả về bình thường, môi trường khôi phục trạng thái của nơi gọi và chuyển điều khiển về điểm tiếp tục:

~~~text
Trước khi hàm con trả về:
┌────────────────────┐
│ Frame hàm_con()    │ ← đỉnh
├────────────────────┤
│ Frame hàm_gọi()    │
└────────────────────┘

Sau khi hàm_con() trả về:
┌────────────────────┐
│ Frame hàm_gọi()    │ ← đỉnh
└────────────────────┘

Điều khiển tiếp tục tại vị trí ngay sau lời gọi.
~~~

Đây là **thu hồi khung khi return**. Trong cách dùng thuật ngữ hẹp, stack unwinding thường nhấn mạnh việc rời khỏi nhiều khung do ngoại lệ hoặc chuyển điều khiển không cục bộ. Trong cách dùng rộng hơn, nó cũng có thể chỉ quá trình khôi phục dần stack khi các lời gọi kết thúc.

### 1.3. Stack frame và tài nguyên không phải cùng một thứ

Một khung stack có thể chứa con trỏ đến tệp đang mở, khóa đang giữ hoặc vùng nhớ cấp phát động. Khi khung bị thu hồi, các byte của khung không còn thuộc lời gọi đó; nhưng điều này **không tự động bảo đảm mọi tài nguyên mà con trỏ trỏ đến đều được giải phóng**.

Ví dụ:

- Một biến cục bộ chứa số nguyên thường không cần thao tác dọn dẹp đặc biệt.
- Một biến chứa handle tệp có thể cần gọi thao tác đóng.
- Một tham chiếu đến vùng nhớ heap có thể cần trả lại cho bộ cấp phát.
- Một khóa đồng bộ cần được nhả trước khi luồng rời khỏi vùng bảo vệ.

Do đó, tháo stack đúng nghĩa thường phải phối hợp **khôi phục khung** với **dọn dẹp tài nguyên** theo quy tắc của runtime và ứng dụng.

## 2. Stack unwinding là gì?

### 2.1. Định nghĩa qua một lỗi được truyền lên

Giả sử hàm main gọi hàm xử lý, hàm này gọi đọc tệp, rồi đọc tệp gọi giải mã. Nếu giải mã phát hiện dữ liệu không hợp lệ và tạo một ngoại lệ, nhưng không có bộ xử lý phù hợp tại khung hiện tại, lỗi có thể được truyền ngược lên chuỗi lời gọi.

**Stack unwinding** là quá trình rời khỏi các khung đang hoạt động theo thứ tự từ khung gần điểm phát sinh nhất về phía nơi gọi, cho đến khi tìm được nơi xử lý lỗi hoặc không còn khung phù hợp. Trong quá trình đó, runtime có thể chạy các thao tác dọn dẹp gắn với từng khung.

~~~text
main()
  └─ xử_lý()
       └─ đọc_tệp()
            └─ giải_mã()  ──► phát sinh lỗi
                  │
                  ▼
             rời frame giải_mã
                  │
                  ▼
             rời frame đọc_tệp
                  │
                  ▼
             rời frame xử_lý
                  │
                  ▼
          tìm được handler trong main
                  │
                  ▼
           tiếp tục tại handler
~~~

Ví dụ này giả định các khung trung gian không xử lý lỗi. Nếu một khung có handler phù hợp, quá trình tìm kiếm dừng tại đó và điều khiển chuyển đến handler sau các bước dọn dẹp cần thiết.

### 2.2. Hai việc khác nhau: tìm handler và rời khung

Một mô hình khái niệm hữu ích tách quá trình xử lý ngoại lệ thành hai câu hỏi:

1. **Tìm nơi xử lý:** có khung nào trên chuỗi lời gọi có handler phù hợp với loại lỗi này không?
2. **Tháo ngăn xếp:** khi đã biết đích xử lý, cần rời những khung nào và chạy thao tác dọn dẹp nào trước khi chuyển đến đó?

Một số runtime native dùng cơ chế xử lý hai pha: pha tìm kiếm xác định handler, pha tháo stack thực hiện cleanup và chuyển quyền. Runtime khác có thể tổ chức các bước theo cách khác hoặc kết hợp chúng. Không nên giả định mọi hệ thống đều có hai pha triển khai tách biệt.

### 2.3. Unwinding không nhất thiết là xóa toàn bộ stack

Nếu lỗi được xử lý tại một hàm ở giữa chuỗi lời gọi, chỉ những khung nằm phía trên khung xử lý cần được rời đi. Các khung bên dưới vẫn còn hoạt động và chương trình có thể tiếp tục sau khi handler hoàn tất.

Nếu không tìm thấy handler phù hợp, ngoại lệ có thể trở thành lỗi không được xử lý. Hệ thống sau đó có thể kết thúc luồng, kết thúc tiến trình, ghi nhận lỗi hoặc áp dụng chính sách riêng. Việc này không đồng nghĩa mọi tài nguyên ứng dụng đều đã được dọn dẹp theo cách bình thường.

## 3. Một ví dụ theo dõi từng khung

Giả sử chương trình có chuỗi lời gọi:

~~~text
main()
  └─ tạo_báo_cáo()
       └─ đọc_dữ_liệu()
            └─ phân_tích()
~~~

Mỗi hàm có một tài nguyên cần quản lý:

- main sở hữu một đối tượng cấu hình.
- tạo_báo_cáo mở một tệp đầu ra.
- đọc_dữ_liệu giữ một khóa bảo vệ bộ đệm.
- phân_tích phát hiện dữ liệu sai và báo lỗi.

Nếu lỗi được xử lý tại main, quá trình tháo stack có thể được hình dung:

| Thứ tự | Khung rời đi | Dọn dẹp cần thực hiện trước khi rời | Trạng thái sau bước |
|---:|---|---|---|
| 1 | phân_tích() | Giải phóng dữ liệu tạm hoặc trạng thái cục bộ cần dọn | đọc_dữ_liệu() trở thành khung trên cùng |
| 2 | đọc_dữ_liệu() | Nhả khóa bộ đệm | tạo_báo_cáo() trở thành khung trên cùng |
| 3 | tạo_báo_cáo() | Đóng hoặc xử lý tệp đầu ra theo chính sách | main trở thành khung trên cùng |
| 4 | Không rời main | Handler ghi log hoặc thông báo lỗi | Chương trình tiếp tục trong main |

Đây là thứ tự từ khung trong cùng ra ngoài. Trình tự cleanup cụ thể trong một khung thường tuân theo quy ước của runtime hoặc cơ chế quản lý tài nguyên. Nếu một hàm có nhiều tài nguyên được thiết lập theo thứ tự lồng nhau, nhiều cơ chế sẽ dọn theo thứ tự ngược lại để bảo đảm phụ thuộc được tháo đúng.

### 3.1. Mã giả minh họa

~~~text
hàm main:
    cấu_hình = tạo_cấu_hình()

    thử:
        tạo_báo_cáo()
    bắt lỗi:
        ghi_log_lỗi()

hàm tạo_báo_cáo:
    tệp = mở_tệp_đầu_ra()
    đọc_dữ_liệu()
    ghi_báo_cáo(tệp)

hàm đọc_dữ_liệu:
    khóa = lấy_khóa_bộ_đệm()
    dữ_liệu = đọc()
    phân_tích(dữ_liệu)
    nhả_khóa(khóa)

hàm phân_tích(dữ_liệu):
    nếu dữ_liệu_không_hợp_lệ:
        phát_sinh_lỗi
~~~

Đoạn mã chỉ mô tả ý định. Trong một triển khai thực tế, nếu lỗi phát sinh trước lệnh nhả khóa, việc nhả khóa phải được gắn với cơ chế cleanup đáng tin cậy; nếu không, luồng khác có thể bị chặn vô thời hạn. Tương tự, tệp đầu ra phải có chính sách đóng hoặc xóa tệp dở dang khi thao tác thất bại.

## 4. Dọn dẹp tài nguyên trong lúc tháo stack

### 4.1. Vì sao cần cleanup?

Một hàm có thể nắm giữ tài nguyên mà hệ thống không tự thu hồi chỉ bằng cách bỏ khung stack:

| Tài nguyên | Cleanup thường cần |
|---|---|
| Tệp hoặc socket | Đóng handle hoặc kết nối |
| Khóa mutex | Nhả khóa |
| Vùng nhớ heap | Trả vùng nhớ cho allocator hoặc chuyển quyền sở hữu rõ ràng |
| Giao dịch dữ liệu | Commit hoặc rollback theo trạng thái |
| Thiết bị hoặc phiên làm việc | Đóng, reset hoặc trả về trạng thái an toàn |
| Tài nguyên hệ thống khác | Gọi API giải phóng tương ứng |

Nếu cleanup bị bỏ qua, chương trình có thể rò rỉ bộ nhớ, giữ khóa, để lại tệp dở dang hoặc giữ tài nguyên ngoài tiến trình lâu hơn dự kiến.

### 4.2. Các cách tổ chức cleanup

Các môi trường khác nhau có thể cung cấp nhiều cơ chế:

- **Khối cleanup/finally:** thao tác dọn dẹp được khai báo để chạy khi rời khối, dù khối kết thúc bình thường hay do ngoại lệ trong phạm vi được hỗ trợ.
- **Quản lý tài nguyên theo phạm vi:** khi đối tượng hoặc handle rời khỏi phạm vi sở hữu, cơ chế runtime gọi thao tác giải phóng tương ứng.
- **Defer/cleanup registration:** đăng ký thao tác sẽ chạy khi rời hàm hoặc phạm vi.
- **Explicit cleanup:** mã ứng dụng tự gọi thao tác đóng/giải phóng và phải bảo đảm mọi đường đi đều xử lý.
- **Resource manager:** một thành phần quản lý tập tài nguyên và thực hiện dọn dẹp khi phạm vi hoặc phiên làm việc kết thúc.

Tên cú pháp thay đổi giữa các ngôn ngữ và nền tảng. Điều quan trọng là **thời điểm cleanup được kích hoạt, thứ tự thực hiện và hành vi khi chính cleanup gặp lỗi**.

### 4.3. Thứ tự cleanup

Nếu một hàm mở tệp rồi lấy khóa, khi rời hàm thường cần nhả khóa trước khi đóng tệp nếu thao tác trên tệp vẫn cần vùng bảo vệ. Trong một mô hình cleanup theo thứ tự ngược, tài nguyên được thiết lập sau sẽ được dọn trước.

~~~text
Thiết lập:
  1. mở tệp
  2. lấy khóa
  3. tạo bộ đệm tạm

Rời phạm vi:
  1. giải phóng bộ đệm tạm
  2. nhả khóa
  3. đóng tệp
~~~

Đây là ví dụ về thứ tự ngược khi tài nguyên được tạo lồng nhau. Thứ tự thực tế phải theo quan hệ phụ thuộc của tài nguyên; không phải lúc nào chỉ đảo ngược danh sách cũng đủ.

### 4.4. Cleanup cũng có thể thất bại

Đóng tệp có thể báo lỗi; rollback giao dịch có thể không thành công; thao tác nhả tài nguyên từ dịch vụ bên ngoài có thể bị gián đoạn. Nếu cleanup phát sinh lỗi trong lúc đang tháo stack vì một lỗi khác, hệ thống cần quy tắc xác định lỗi nào được giữ lại, lỗi nào được ghi nhận bổ sung và liệu quá trình tháo stack có tiếp tục an toàn không.

Một số runtime hạn chế việc phát sinh ngoại lệ mới trong cleanup; một số cơ chế có thể thay thế lỗi ban đầu bằng lỗi cleanup; một số khác lưu nhiều lỗi để báo cáo sau. Vì vậy cleanup nên ngắn, có thể dự đoán, tránh phụ thuộc không cần thiết và có quy tắc xử lý lỗi rõ ràng.

## 5. Truyền lỗi qua các khung gọi

### 5.1. Handler gần nhất phù hợp

Trong mô hình ngoại lệ, một lỗi được truyền ngược qua chuỗi lời gọi cho đến khi gặp handler có thể tiếp nhận loại lỗi đó. Handler có thể:

- Ghi nhận và xử lý lỗi tại chỗ.
- Chuyển đổi lỗi thành một dạng khác phù hợp với lớp hiện tại.
- Thử khôi phục trạng thái rồi tiếp tục.
- Truyền lỗi tiếp lên tầng gọi cao hơn.
- Chọn dừng tác vụ hoặc kết thúc chương trình theo chính sách.

Một handler chỉ nên xử lý lỗi khi nó có đủ ngữ cảnh và khả năng phục hồi. Nếu chỉ bắt lỗi để bỏ qua, chương trình có thể tiếp tục trong trạng thái không nhất quán.

### 5.2. Lỗi được xử lý tại khung hiện tại

Nếu một hàm có handler phù hợp ngay trong khung của nó, runtime có thể chuyển điều khiển đến handler mà không cần rời khỏi các khung gọi bên ngoài. Các khung lồng bên trong vị trí phát sinh vẫn có thể phải được tháo.

~~~text
main()
  └─ xử_lý()
       └─ đọc()
            └─ phân_tích() ──► lỗi
                  │
                  ▼
           handler trong đọc()
                  │
                  ▼
           đọc() tiếp tục hoặc trả kết quả lỗi
                  │
                  ▼
              xử_lý()
~~~

Trong ví dụ này, phân_tích rời đi; đọc vẫn còn vì handler nằm trong khung của nó. Việc đọc tiếp tục bình thường hay trả lỗi lên trên là quyết định của logic xử lý.

### 5.3. Chuyển đổi và bao bọc lỗi

Một tầng có thể chuyển lỗi mức thấp thành lỗi có ý nghĩa hơn cho tầng gọi. Ví dụ, lỗi đọc thiết bị có thể được chuyển thành lỗi không thể tải dữ liệu; lỗi chi tiết ban đầu nên được giữ lại làm nguyên nhân để chẩn đoán.

Việc chuyển đổi lỗi không nhất thiết tạo thêm một lần tháo stack hoàn toàn mới. Nó có thể xảy ra trong handler hiện tại, sau đó lỗi mới được truyền tiếp nếu không được xử lý.

Không nên làm mất thông tin quan trọng như mã lỗi, nguyên nhân, định danh yêu cầu hoặc trạng thái tài nguyên khi chuyển lỗi giữa các lớp.

## 6. Tháo stack khi các kiểu thoát luồng điều khiển khác nhau

Không phải mọi cách rời khỏi một hàm đều có cùng ngữ nghĩa. Cần phân biệt:

| Cách rời luồng điều khiển | Điều xảy ra với khung | Cleanup có được bảo đảm? |
|---|---|---|
| **Return bình thường** | Khung hiện tại được thu hồi, điều khiển về nơi gọi | Cleanup theo quy ước return của môi trường có thể chạy |
| **Ngoại lệ được xử lý** | Có thể rời nhiều khung đến handler phù hợp | Các cleanup được đăng ký theo cơ chế ngoại lệ thường chạy trong phạm vi được hỗ trợ |
| **Lỗi được trả về bằng mã trạng thái** | Các hàm trả về lần lượt theo logic thông thường | Cleanup chỉ chạy nếu từng đường trả về thực hiện đúng |
| **Hủy tác vụ hợp tác** | Tác vụ rời điểm chờ/điểm kiểm tra và kết thúc theo quy tắc | Cleanup có thể chạy nếu cơ chế hủy hỗ trợ và tác vụ hợp tác |
| **Chuyển điều khiển không cục bộ** | Bỏ qua một số khung để quay về điểm đã lưu | Tùy cơ chế; có thể bỏ qua cleanup thông thường nếu không được tích hợp |
| **Crash hoặc bị kết thúc cưỡng bức** | Tiến trình/luồng có thể dừng mà không đi qua đường return bình thường | Không bảo đảm cleanup ở mức ứng dụng |

### 6.1. Trả mã lỗi (error code)

Một số hệ thống không dùng ngoại lệ để truyền lỗi. Hàm trả về mã trạng thái hoặc cặp kết quả/lỗi; mỗi tầng kiểm tra kết quả và quyết định trả tiếp, xử lý hoặc phục hồi.

~~~text
kết_quả = đọc_dữ_liệu()
nếu kết_quả.lỗi:
    đóng_tài_nguyên_đang_mở()
    trả_về_lỗi(kết_quả.lỗi)

xử_lý(kết_quả.giá_trị)
~~~

Trong mô hình này, không có một cơ chế exception unwinding tự động chỉ vì mã lỗi được trả về. Hàm vẫn kết thúc qua return thông thường. Cleanup phải được tổ chức rõ ràng trên mọi đường đi có thể rời phạm vi.

### 6.2. Chuyển điều khiển không cục bộ

Một số nền tảng có cơ chế nhảy không cục bộ, cho phép chuyển từ vị trí hiện tại về một điểm đã lưu trước đó, bỏ qua một số lời gọi trung gian. Nếu cơ chế đó không phối hợp với runtime cleanup, các thao tác dọn dẹp gắn với những khung bị bỏ qua có thể không được thực hiện.

Đây là lý do các cơ chế chuyển điều khiển không cục bộ cần tuân thủ giới hạn rõ ràng. Không thể giả định rằng mọi cách rời khỏi hàm đều kích hoạt destructor, finally hoặc cleanup callback.

### 6.3. Crash, kill và mất nguồn

Nếu tiến trình bị kết thúc cưỡng bức, CPU gặp lỗi nghiêm trọng, máy mất điện hoặc hệ thống reset, chương trình có thể không còn cơ hội chạy mã cleanup. Hệ điều hành có thể thu hồi tài nguyên thuộc tiến trình như không gian địa chỉ và handle, nhưng các tác động bên ngoài như giao dịch từ xa, dữ liệu đã ghi dở hoặc thiết bị đang ở trạng thái không an toàn vẫn cần cơ chế phục hồi riêng.

Với công việc quan trọng, nên thiết kế:

- Ghi dữ liệu theo cách nguyên tử hoặc có thể phục hồi.
- Dùng transaction, journal hoặc checkpoint khi phù hợp.
- Có watchdog hoặc supervisor để phát hiện tiến trình không đáp ứng.
- Có quy trình khởi động lại và đối soát trạng thái sau crash.
- Không dựa duy nhất vào cleanup trong bộ nhớ để bảo đảm tính nhất quán lâu dài.

## 7. Hủy tác vụ và tháo stack

### 7.1. Hủy hợp tác

Trong runtime có tác vụ hoặc luồng dài hạn, một thành phần có thể yêu cầu tác vụ dừng. Với **cooperative cancellation**, tác vụ kiểm tra tín hiệu hủy tại các điểm an toàn, ngừng nhận công việc mới, hoàn tất hoặc rollback phần đang làm và thực hiện cleanup trước khi kết thúc.

~~~text
Đang thực hiện công việc
          │
          ▼
Kiểm tra yêu cầu hủy
      │           │
   Không hủy     Có yêu cầu
      │           │
      ▼           ▼
Tiếp tục      Dừng nhận việc mới
                  │
                  ▼
             Dọn tài nguyên
                  │
                  ▼
             Trả trạng thái hủy
~~~

Yêu cầu hủy không nhất thiết có hiệu lực ngay khi được gửi. Nếu tác vụ đang mắc trong một lời gọi không thể ngắt hoặc không kiểm tra tín hiệu, nó có thể chưa dừng được.

### 7.2. Hủy cưỡng bức

Hủy cưỡng bức có thể dừng luồng hoặc tiến trình mà không cho mã ứng dụng đi qua các điểm cleanup thông thường. Nếu luồng đang giữ khóa, cập nhật cấu trúc dùng chung hoặc thực hiện giao dịch, trạng thái có thể bị bỏ dở.

Vì vậy, hệ thống thường ưu tiên hủy hợp tác khi cần bảo đảm dọn dẹp. Hủy cưỡng bức chỉ nên được xem như biện pháp cuối cùng với hiểu biết rõ về tài nguyên nào có thể bị bỏ lại.

### 7.3. Tác vụ bất đồng bộ và stack logic

Một tác vụ bất đồng bộ có thể tạm dừng tại điểm chờ rồi tiếp tục sau đó. Trong khoảng chờ, trạng thái của tác vụ có thể được lưu trong một đối tượng hoặc cấu trúc runtime thay vì giữ nguyên một stack frame của luồng hệ điều hành.

Khi lỗi xảy ra, runtime có thể truyền lỗi qua chuỗi lời gọi logic hoặc các continuation đã lưu. Đây có thể được gọi là **logical stack unwinding**, dù các khung vật lý trên call stack của luồng có thể đã kết thúc từ trước.

Do đó cần phân biệt:

- **Physical call stack:** các khung đang chiếm stack của luồng tại thời điểm hiện tại.
- **Logical/async call chain:** quan hệ gọi hoặc chờ được runtime lưu để tiếp tục, truy vết và truyền lỗi.

Hai chuỗi có thể không trùng nhau hoàn toàn. Điều này ảnh hưởng đến stack trace, gỡ lỗi và thứ tự cleanup trong hệ thống bất đồng bộ.

## 8. Cơ chế runtime hỗ trợ tháo stack

### 8.1. Thông tin để khôi phục khung

Để tháo một khung, runtime hoặc công cụ gỡ lỗi cần biết cách khôi phục trạng thái của khung trước đó. Thông tin này có thể đến từ:

- Frame pointer hoặc quy ước bố trí stack.
- Bản đồ unwind được sinh khi xây dựng.
- Metadata về thanh ghi đã lưu, vị trí stack và quy tắc khôi phục.
- Thông tin ngoại lệ hoặc handler gắn với vùng mã.
- Metadata runtime cho coroutine, task hoặc continuation.

Trên một số nền tảng native, thông tin unwind được lưu trong bảng riêng để không cần giữ frame pointer theo cách đơn giản ở mọi hàm. Trên nền tảng khác, debugger hoặc runtime dựa vào frame pointer, quy ước gọi hoặc metadata khác.

Không phải mọi mã máy đều có thông tin unwind đầy đủ. Khi thiếu hoặc sai metadata, việc xử lý ngoại lệ, backtrace hoặc phục hồi stack có thể thất bại hoặc chỉ cung cấp thông tin hạn chế.

### 8.2. Cleanup gắn với phạm vi

Runtime có thể duy trì thông tin về thao tác cleanup cần chạy khi rời một phạm vi. Thông tin đó có thể được mã hóa trực tiếp trong mã, trong metadata hoặc được quản lý bởi cấu trúc runtime.

~~~text
Vào phạm vi:
  đăng ký cleanup: nhả khóa
  đăng ký cleanup: đóng tệp

Khi rời phạm vi:
  chạy cleanup theo quy tắc đã định
  khôi phục stack frame trước
~~~

Một số cơ chế thực hiện cleanup bằng mã được chèn vào mọi đường thoát; cơ chế khác gọi handler hoặc callback khi unwinding. Cách triển khai khác nhau nhưng phải bảo đảm các đường thoát được hỗ trợ có hành vi nhất quán.

### 8.3. Stack trace và quan sát lỗi

Khi lỗi xảy ra, runtime hoặc công cụ có thể tạo **stack trace**: danh sách các khung gọi từ nơi lỗi phát sinh về phía các hàm gọi trước đó. Stack trace giúp xác định đường đi dẫn đến lỗi.

Stack trace không phải chính quá trình tháo stack. Nó là thông tin quan sát được tạo từ stack hiện tại, metadata unwind hoặc chuỗi gọi logic. Tối ưu hóa như inline, tail-call hoặc coroutine có thể làm stack trace khác với cấu trúc hàm trong mã nguồn.

## 9. Các trường hợp cần phân biệt

### 9.1. Stack unwinding không phải stack overflow

**Stack unwinding** là quá trình rời khỏi các khung stack và khôi phục điều khiển. **Stack overflow** là tình trạng sử dụng stack vượt giới hạn hoặc không còn vùng hợp lệ để mở rộng.

Stack overflow có thể khiến hệ thống phát sinh lỗi hoặc tín hiệu, nhưng việc xử lý nó an toàn phụ thuộc nền tảng. Nếu stack đã cạn, chạy thêm cleanup trên chính stack đó có thể không khả thi; một số hệ thống có stack dự phòng hoặc cơ chế xử lý đặc biệt.

### 9.2. Stack unwinding không phải thu gom rác

**Garbage collection** thu hồi các đối tượng heap không còn được tham chiếu theo chính sách của bộ quản lý bộ nhớ. **Stack unwinding** rời các khung gọi và có thể kích hoạt cleanup gắn với phạm vi.

Một đối tượng heap có thể vẫn còn được tham chiếu sau khi hàm tạo ra nó đã trả về; ngược lại, một stack frame có thể được thu hồi trong khi đối tượng mà nó tham chiếu vẫn tồn tại ở heap hoặc vùng khác. Hai cơ chế giải quyết vòng đời khác nhau.

### 9.3. Stack unwinding không tự rollback mọi tác động

Đóng handle hoặc giải phóng vùng nhớ không tự đảo ngược một thao tác đã gửi đến hệ thống ngoài. Nếu chương trình đã gửi lệnh chuyển tiền, ghi dữ liệu từ xa hoặc kích hoạt thiết bị, tháo stack không thể tự làm tác động đó biến mất.

Rollback cần được thiết kế ở tầng nghiệp vụ hoặc tầng giao dịch. Cleanup có thể đóng kết nối hoặc yêu cầu hủy giao dịch nếu hệ thống hỗ trợ, nhưng không thể giả định mọi thao tác đều có thể hoàn tác.

### 9.4. Không phải mọi lỗi đều được truyền bằng exception

Lỗi có thể được biểu diễn bằng:

- Ngoại lệ được runtime truyền qua stack.
- Mã trạng thái hoặc giá trị kết quả.
- Thông điệp gửi đến tác vụ khác.
- Tín hiệu hoặc sự kiện lỗi.
- Dừng tiến trình hoặc reset hệ thống.

Chỉ các cơ chế có quy tắc truyền điều khiển và cleanup tương ứng mới thực hiện unwinding theo nghĩa ngoại lệ. Khi đọc tài liệu của một runtime, cần xác định lỗi đang đi theo cơ chế nào.

## 10. Thiết kế cleanup đáng tin cậy

Một số nguyên tắc giúp giảm lỗi khi tháo stack:

1. **Gắn tài nguyên với phạm vi sở hữu rõ ràng.** Thành phần mở tài nguyên hoặc nhận quyền sở hữu phải xác định ai chịu trách nhiệm đóng/giải phóng.
2. **Dùng cơ chế cleanup tự động khi có thể.** Scope guard, finally, RAII hoặc defer giúp giảm số đường thoát phải xử lý thủ công.
3. **Giữ cleanup ngắn và có thể dự đoán.** Tránh thao tác dài, chờ vô hạn hoặc phụ thuộc vào thành phần có thể đã hỏng.
4. **Xử lý lỗi trong cleanup.** Không để lỗi dọn dẹp làm mất hoàn toàn lỗi gốc hoặc khiến trạng thái trở nên khó chẩn đoán.
5. **Không giả định mọi kiểu kết thúc đều chạy cleanup.** Crash, kill, mất điện và một số chuyển điều khiển không cục bộ có thể bỏ qua cleanup ứng dụng.
6. **Thiết kế tác động bên ngoài có thể phục hồi.** Dùng transaction, journal, idempotency hoặc đối soát nếu thao tác cần tính nhất quán.
7. **Kiểm thử nhiều đường thoát.** Bao gồm return bình thường, lỗi ở từng bước, hủy tác vụ và lỗi phát sinh ngay trong cleanup.

### 10.1. Ví dụ về sở hữu tài nguyên

Giả sử một hàm phải mở tệp và khóa bộ đệm:

~~~text
hàm xử_lý:
    tệp = mở_tệp()
    nếu mở_thất_bại:
        trả_về lỗi

    khóa = lấy_khóa()
    nếu lấy_khóa_thất_bại:
        đóng_tệp(tệp)
        trả_về lỗi

    thử:
        đọc_và_xử_lý(tệp)
    cuối_cùng:
        nhả_khóa(khóa)
        đóng_tệp(tệp)
~~~

Đoạn mã minh họa ý tưởng, không phải cú pháp của ngôn ngữ cụ thể. Trong triển khai thực tế, thao tác lấy khóa cũng cần có quy tắc cleanup nếu lỗi có thể phát sinh sau khi khóa đã được lấy. Cơ chế quản lý tài nguyên theo phạm vi có thể làm rõ trách nhiệm và giảm nguy cơ bỏ sót.

### 10.2. Không để cleanup phụ thuộc vào thứ tự tình cờ

Nếu hai tài nguyên phụ thuộc nhau, cần dọn theo thứ tự có chủ đích. Ví dụ, một đối tượng stream có thể phụ thuộc vào handle tệp nền; cần flush/đóng stream trước khi đóng handle. Một khóa bảo vệ cấu trúc dữ liệu cần được nhả sau khi mọi thao tác trên cấu trúc đã kết thúc.

Hãy mô tả quan hệ sở hữu và phụ thuộc thay vì chỉ dựa vào vị trí các lệnh trong mã. Điều đó giúp cleanup vẫn đúng khi có thêm đường lỗi hoặc khi cấu trúc hàm được thay đổi.

## 11. Chẩn đoán vấn đề liên quan đến tháo stack

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Lỗi được báo ở hàm gọi rất xa nơi phát sinh | Ngoại lệ truyền qua nhiều frame | Đọc stack trace từ dưới lên và xác định điểm phát sinh đầu tiên |
| Khóa vẫn bị giữ sau khi xử lý lỗi | Cleanup không chạy hoặc không được đăng ký đúng | Kiểm tra mọi đường thoát và cơ chế nhả khóa |
| Tệp hoặc socket bị rò rỉ sau lỗi | Handle không được đóng khi frame rời đi | Kiểm tra quyền sở hữu và cleanup theo phạm vi |
| Lỗi cleanup che mất lỗi ban đầu | Cleanup phát sinh lỗi mới trong lúc unwinding | Kiểm tra chính sách lưu lỗi gốc và lỗi cleanup |
| Stack trace thiếu hoặc sai khung | Thiếu unwind metadata, tối ưu hóa hoặc stack bị hỏng | Kiểm tra metadata, frame pointer, symbols và build tương ứng |
| Chương trình dừng đột ngột mà không có cleanup | Crash, kill hoặc chuyển điều khiển bỏ qua cơ chế cleanup | Phân biệt exception được xử lý với kết thúc cưỡng bức |
| Tác vụ hủy nhưng vẫn giữ tài nguyên | Tác vụ không kiểm tra cancellation hoặc cleanup không hoàn tất | Kiểm tra điểm hủy hợp tác và timeout |
| Lỗi xuất hiện sau khi rời hàm | Tham chiếu đến dữ liệu đã hết thời gian sống hoặc trạng thái chia sẻ sai | Kiểm tra ownership, lifetime và tham chiếu còn sót |

### 11.1. Quy trình lần theo lỗi

1. Xác định **điểm phát sinh** lỗi và loại lỗi.
2. Đọc chuỗi lời gọi để tìm các khung đang hoạt động.
3. Xác định handler nào được chọn hoặc vì sao không có handler.
4. Liệt kê tài nguyên được sở hữu ở từng khung.
5. Kiểm tra cleanup nào đã chạy, cleanup nào bị bỏ qua hoặc thất bại.
6. Xác minh trạng thái sau khi handler hoặc tác vụ kết thúc.
7. Nếu tiến trình bị crash/kill, kiểm tra cơ chế phục hồi bên ngoài thay vì giả định cleanup trong ứng dụng đã chạy.

Stack trace cho biết đường gọi nhưng không phải lúc nào cũng chứng minh chính xác cleanup nào đã chạy. Cần log, trace tài nguyên hoặc công cụ chẩn đoán tương ứng để xác minh.

## 12. Ví dụ tổng hợp: xử lý yêu cầu có lỗi

Một dịch vụ xử lý yêu cầu theo chuỗi:

~~~text
worker()
  └─ xử_lý_yêu_cầu()
       ├─ mở_kết_nối()
       ├─ đọc_bản_tin()
       └─ xác_minh_bản_tin()
~~~

Nếu xác minh thất bại:

1. xác_minh_bản_tin báo lỗi.
2. Runtime tìm handler gần nhất.
3. Nếu không có handler trong xác_minh_bản_tin, khung này rời đi.
4. Nếu đọc_bản_tin không xử lý, khung đó rời đi; tài nguyên cục bộ phải được dọn.
5. xử_lý_yêu_cầu có thể bắt lỗi, ghi nhận request ID và chuyển kết quả thất bại.
6. worker hoàn tất work item rồi quay về pool để nhận công việc khác.

~~~text
Phát sinh lỗi ở xác_minh_bản_tin
               │
               ▼
Tháo frame xác_minh_bản_tin
               │
               ▼
Tháo frame đọc_bản_tin
  - giải phóng buffer
  - đóng hoặc trả kết nối theo chính sách
               │
               ▼
Handler trong xử_lý_yêu_cầu
  - ghi nhận lỗi
  - trả trạng thái thất bại
               │
               ▼
worker hoàn tất work item
               │
               ▼
Worker quay lại hàng đợi
~~~

Ví dụ này kết nối stack unwinding với vòng đời worker: **lỗi của một work item không nhất thiết làm worker thread kết thúc**. Nếu lỗi được xử lý đúng và trạng thái worker được khôi phục, cùng một luồng có thể tiếp tục phục vụ công việc tiếp theo.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Stack unwinding thường diễn ra theo hướng nào?

**Trả lời:** Từ khung gần nơi phát sinh lỗi nhất đi ngược về các khung gọi trước đó, cho đến khi tìm được handler phù hợp hoặc hết phạm vi xử lý.

**Câu 2.** Khi một stack frame bị thu hồi, mọi tài nguyên mà nó từng sử dụng có tự động được giải phóng không?

**Trả lời:** Không. Vùng stack của khung được thu hồi theo cơ chế thực thi, nhưng handle tệp, socket, khóa và vùng heap cần cleanup theo quy tắc sở hữu tài nguyên.

**Câu 3.** Stack unwinding có luôn rời toàn bộ stack của tiến trình không?

**Trả lời:** Không. Nếu có handler phù hợp ở một khung giữa chuỗi gọi, chỉ các khung phía trên handler cần rời đi; các khung bên dưới vẫn có thể tiếp tục.

**Câu 4.** Trả về mã lỗi có tự kích hoạt exception unwinding không?

**Trả lời:** Không. Mã lỗi thường được xử lý qua các lần return thông thường. Cleanup phải được tổ chức trên những đường trả về tương ứng.

**Câu 5.** Vì sao crash hoặc kết thúc cưỡng bức không bảo đảm cleanup của ứng dụng?

**Trả lời:** CPU hoặc hệ điều hành có thể dừng tiến trình mà không chuyển điều khiển qua các đoạn cleanup của từng khung. Hệ điều hành có thể thu hồi tài nguyên tiến trình, nhưng không thể tự đảo ngược mọi tác động bên ngoài.

**Câu 6.** Stack unwinding có giống garbage collection không?

**Trả lời:** Không. Unwinding rời khung gọi và có thể kích hoạt cleanup; garbage collection thu hồi đối tượng heap không còn được tham chiếu theo chính sách của bộ quản lý bộ nhớ.

**Câu 7.** Hủy hợp tác khác hủy cưỡng bức ở điểm nào?

**Trả lời:** Hủy hợp tác cho tác vụ cơ hội kiểm tra yêu cầu dừng và dọn dẹp tại điểm an toàn. Hủy cưỡng bức có thể kết thúc luồng trước khi cleanup hoàn tất.

**Câu 8.** Stack trace có phải chính quá trình stack unwinding không?

**Trả lời:** Không. Stack trace là thông tin về chuỗi gọi được tạo để quan sát hoặc gỡ lỗi; unwinding là quá trình thực sự rời các khung và chuyển điều khiển.

## 14. Tóm lược tư duy

**Stack unwinding** là quá trình rời khỏi một hoặc nhiều khung thực thi theo thứ tự ngược chuỗi gọi, thường khi ngoại lệ hoặc một chuyển điều khiển không cục bộ được truyền lên. Runtime cần khôi phục trạng thái gọi hàm, tìm handler phù hợp và thực hiện các cleanup được đăng ký cho những khung bị rời.

Không nên đồng nhất việc thu hồi stack frame với giải phóng mọi tài nguyên, cũng không nên giả định mọi cách kết thúc đều chạy cleanup. Return bình thường, exception, mã lỗi, hủy hợp tác, chuyển điều khiển không cục bộ và crash có thể có quy tắc rất khác nhau. Hiểu rõ các ranh giới đó giúp thiết kế xử lý lỗi và quản lý tài nguyên đáng tin cậy trong runtime của phần mềm nói chung.
