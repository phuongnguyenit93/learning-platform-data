# Dữ liệu lồng nhau, độ sâu và kích thước tối đa

Nhiều chức năng nhận dữ liệu có cấu trúc thay vì một giá trị đơn lẻ. Một request có thể chứa đối tượng lồng nhau, mảng các đối tượng, các trường con hoặc danh sách nhiều cấp. Khi thiết kế kiểm thử, người kiểm thử cần xác minh cả nội dung và cấu trúc dữ liệu: dữ liệu có đúng cú pháp, đúng miền giá trị, đúng quan hệ giữa các trường, nằm trong giới hạn độ sâu và không vượt kích thước tối đa hay không.

Dữ liệu lồng nhau tạo ra các rủi ro khác với dữ liệu phẳng. Một payload có thể nhỏ nhưng lồng rất sâu; payload khác có thể nông nhưng chứa rất nhiều phần tử hoặc chuỗi dài. Vì vậy, cần phân biệt ít nhất ba khía cạnh:

- **Độ sâu (nesting depth):** số cấp đối tượng hoặc mảng lồng bên trong nhau.
- **Số lượng cấu trúc và phần tử:** số đối tượng, mảng, khóa, phần tử hoặc nút dữ liệu.
- **Kích thước (payload size):** lượng dữ liệu được đo theo byte hoặc đơn vị được đặc tả.

Bài học này trình bày cách phân tích các miền dữ liệu đó, thiết kế test case ở giới hạn, kiểm tra dữ liệu lồng nhau hợp lệ và không hợp lệ, và truy vết kết quả về yêu cầu. Mục tiêu là tạo test case có đầu vào cụ thể, kỳ vọng rõ ràng và độ bao phủ phù hợp với rủi ro của chức năng.

## 1. Hiểu cấu trúc dữ liệu lồng nhau

Dữ liệu lồng nhau là dữ liệu mà một giá trị có thể chứa một cấu trúc khác. Trong JSON, một đối tượng có thể chứa đối tượng con hoặc mảng; mỗi phần tử của mảng lại có thể là đối tượng hoặc mảng khác.

Ví dụ payload đăng ký khóa học:

~~~json
{
  "student": {
    "id": "STU-1042",
    "profile": {
      "name": "Nguyen An",
      "contacts": {
        "email": "an@example.test",
        "phone": "0900000000"
      }
    }
  },
  "course": {
    "code": "QA-101",
    "sessions": [
      {
        "date": "2026-12-15",
        "room": {
          "building": "A",
          "number": "204"
        }
      }
    ]
  }
}
~~~

Payload này có nhiều tầng dữ liệu: thông tin học viên, hồ sơ, liên hệ, khóa học, buổi học và phòng học. Một lỗi có thể xảy ra khi parser không đọc hết cấu trúc, bộ xác thực bỏ qua một trường con, hoặc logic nghiệp vụ xử lý sai một phần tử trong mảng.

### 1.1. Các dạng cấu trúc thường gặp

| Dạng | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| Đối tượng chứa đối tượng | student.profile.address | Trường con có đúng kiểu và có bắt buộc không |
| Đối tượng chứa mảng | course.sessions[] | Số phần tử, thứ tự và nội dung từng phần tử |
| Mảng chứa đối tượng | items[0].productId | Mọi phần tử có tuân thủ schema không |
| Mảng lồng nhau | groups[].members[] | Độ sâu, số nhóm và số thành viên |
| Cấu trúc hỗn hợp | order.items[].options[] | Quan hệ giữa cấp cha và cấp con |
| Trường có thể null | profile.middleName | Phân biệt null, thiếu và giá trị rỗng |

Cấu trúc cần kiểm tra phải xuất phát từ hợp đồng dữ liệu hoặc yêu cầu đã xác nhận. Không nên giả định mọi trường đều bắt buộc, hoặc mọi mảng đều phải có ít nhất một phần tử.

### 1.2. Cú pháp hợp lệ và cấu trúc hợp lệ

Một payload có thể đúng cú pháp JSON nhưng sai cấu trúc hoặc sai nghiệp vụ.

Ví dụ JSON hợp lệ về cú pháp:

~~~json
{
  "student": {
    "id": 1042
  }
}
~~~

Nếu hợp đồng yêu cầu student.id là chuỗi, payload trên không hợp lệ về schema dù parser có thể đọc được.

Cần phân biệt:

- **Lỗi cú pháp:** dấu ngoặc, dấu phẩy, dấu nháy hoặc biểu diễn giá trị không đúng định dạng.
- **Lỗi cấu trúc/schema:** thiếu trường bắt buộc, sai kiểu, sai cấu trúc lồng hoặc trường không được phép.
- **Lỗi miền giá trị:** giá trị đúng kiểu nhưng nằm ngoài miền được phép.
- **Lỗi nghiệp vụ:** dữ liệu đúng cú pháp và schema nhưng vi phạm quy tắc, ví dụ mã khóa học không tồn tại hoặc học viên không đủ điều kiện đăng ký.

Các loại lỗi này có thể được xử lý ở các lớp khác nhau. Test case cần xác định mục tiêu đang kiểm tra và kết quả mong đợi theo hợp đồng API hoặc giao diện.

## 2. Xác định độ sâu của dữ liệu

Độ sâu lồng nhau cho biết cấu trúc có bao nhiêu cấp. Tuy nhiên, các hệ thống có thể đếm độ sâu theo quy ước khác nhau. Một số tính đối tượng gốc là cấp 1; một số xem gốc là cấp 0. Vì vậy, yêu cầu phải định nghĩa cách tính trước khi thiết kế test.

Ví dụ:

~~~json
{
  "a": {
    "b": {
      "c": "value"
    }
  }
}
~~~

Nếu tính đối tượng gốc là cấp 1, đường dẫn a là cấp 2, b là cấp 3 và giá trị c nằm tại cấp 4 theo cách đếm đường dẫn có chứa đối tượng gốc. Một công cụ khác có thể chỉ đếm số lần đi vào đối tượng con. Khi giới hạn là 4, khác biệt quy ước này có thể làm kết quả kiểm tra khác nhau.

### 2.1. Định nghĩa quy ước độ sâu trong test

Trước khi tạo dữ liệu, hãy ghi rõ:

- Đối tượng hoặc mảng gốc được tính là cấp mấy.
- Mỗi đối tượng con có tăng độ sâu không.
- Mỗi mảng có tăng độ sâu không.
- Phần tử bên trong mảng có được tính là cấp riêng không.
- Giá trị nguyên thủy như chuỗi, số, boolean và null có làm tăng độ sâu không.
- Độ sâu được tính theo nhánh sâu nhất hay theo một quy tắc khác.
- Giới hạn áp dụng cho toàn payload hay từng nhánh.

Một quy ước thường dùng là: cấu trúc gốc có độ sâu 1; mỗi lần đi vào một đối tượng hoặc mảng con thì độ sâu tăng 1; giá trị nguyên thủy không làm tăng độ sâu. Nếu dự án dùng quy ước khác, phải thay đổi cách tạo dữ liệu và kỳ vọng cho phù hợp.

### 2.2. Độ sâu tối đa và độ sâu thực tế

Giả sử API cho phép độ sâu tối đa là 5 theo quy ước đã xác nhận. Khi đó cần phân biệt:

- Payload có độ sâu 4: nằm dưới giới hạn.
- Payload có độ sâu 5: đúng giới hạn.
- Payload có độ sâu 6: vượt giới hạn.

Nếu chỉ thử payload nông và payload rất sâu, nhóm có thể không phát hiện lỗi tại đúng ranh giới. Hãy tạo dữ liệu có độ sâu được kiểm soát và xác minh kết quả.

| Test case | Độ sâu | Vị trí so với giới hạn 5 | Kết quả mong đợi |
|---|---:|---|---|
| TC-DEPTH-01 | 4 | Dưới giới hạn | Chấp nhận nếu các điều kiện khác hợp lệ |
| TC-DEPTH-02 | 5 | Đúng giới hạn | Chấp nhận |
| TC-DEPTH-03 | 6 | Vượt giới hạn | Từ chối theo lỗi giới hạn độ sâu |

Giới hạn 5 chỉ là số minh họa. Trong dự án thực tế, dùng giá trị đã được xác nhận từ schema, cấu hình hoặc hợp đồng dịch vụ.

### 2.3. Độ sâu không đồng nghĩa với số lượng phần tử

Một cấu trúc có thể rất sâu nhưng mỗi cấp chỉ có một trường:

~~~json
{
  "node": {
    "node": {
      "node": {
        "value": "x"
      }
    }
  }
}
~~~

Một cấu trúc khác có thể chỉ sâu hai cấp nhưng có hàng nghìn phần tử:

~~~json
{
  "items": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
~~~

Hai payload này kiểm tra những giới hạn khác nhau. Không nên dùng số lượng phần tử để suy ra độ sâu hoặc ngược lại. Cần thiết kế test riêng cho từng giới hạn và thêm test kết hợp khi có tương tác.

## 3. Xác định kích thước tối đa của payload

Kích thước payload thường được đo theo byte, nhưng cần xác định đo ở lớp nào và tại thời điểm nào. Kích thước có thể khác nhau giữa dữ liệu gốc, dữ liệu mã hóa, dữ liệu nén và dữ liệu sau giải nén.

Các giới hạn có thể áp dụng cho:

- Một trường văn bản.
- Một phần tử hoặc một đối tượng con.
- Toàn bộ request body.
- Một tệp đính kèm.
- Tổng các tệp đính kèm.
- Một thông điệp trong hàng đợi.
- Dữ liệu được lưu sau khi chuẩn hóa hoặc chuyển đổi.

### 3.1. Đơn vị đo cần được xác nhận

Không được dùng lẫn byte, KB, KiB, MB và MiB.

| Đơn vị | Quan hệ |
|---|---:|
| 1 byte | 8 bit |
| 1 kB | 1.000 byte |
| 1 KiB | 1.024 byte |
| 1 MB | 1.000.000 byte |
| 1 MiB | 1.048.576 byte |

Ví dụ, giới hạn 1 MiB tương đương 1.048.576 byte. Nếu yêu cầu ghi “1 MB”, cần biết hệ thống hiểu theo hệ thập phân hay nhị phân. Không tự chọn đơn vị khi tài liệu chưa rõ.

### 3.2. Kích thước ký tự và kích thước byte

Số ký tự không bằng số byte. Một chuỗi ASCII thường dùng một byte cho mỗi ký tự trong UTF-8, trong khi nhiều ký tự tiếng Việt có dấu hoặc emoji cần nhiều byte hơn.

Ví dụ, hai chuỗi có cùng số ký tự hiển thị có thể có kích thước UTF-8 khác nhau. Vì vậy:

- Nếu yêu cầu giới hạn độ dài văn bản theo ký tự, kiểm tra theo quy tắc đếm ký tự.
- Nếu yêu cầu giới hạn payload theo byte, đo số byte sau khi mã hóa đúng định dạng.
- Nếu dữ liệu được mã hóa Base64, kích thước truyền có thể lớn hơn dữ liệu nhị phân gốc.
- Nếu dữ liệu được nén, cần xác định giới hạn áp dụng trước hay sau giải nén.

Không nên tạo test chỉ bằng cách đếm ký tự trong trình soạn thảo rồi cho rằng payload nằm đúng giới hạn byte.

### 3.3. Biên kích thước payload

Giả sử API chấp nhận request body tối đa 64 KiB, bao gồm đúng 65.536 byte. Các trường hợp cần kiểm tra:

| Test case | Kích thước body | Kết quả mong đợi |
|---|---:|---|
| TC-SIZE-01 | 65.535 byte | Chấp nhận nếu nội dung hợp lệ |
| TC-SIZE-02 | 65.536 byte | Chấp nhận |
| TC-SIZE-03 | 65.537 byte | Từ chối do vượt giới hạn |

Cần tạo payload có kích thước chính xác, không chỉ ước lượng từ số ký tự. Đối với JSON, dấu ngoặc, dấu phẩy, tên trường, dấu nháy, khoảng trắng và ký tự mã hóa đều góp vào số byte được truyền.

### 3.4. Đo ở lớp nào?

Một request có thể đi qua nhiều thành phần:

~~~text
Client
  |
  v
API Gateway / Reverse Proxy
  |
  v
HTTP Server / Parser
  |
  v
Schema Validation
  |
  v
Business Service
  |
  v
Database / Message Queue
~~~

Mỗi lớp có thể có giới hạn riêng. Ví dụ, gateway giới hạn body 64 KiB, trong khi dịch vụ nghiệp vụ cho phép 128 KiB. Request lớn hơn 64 KiB sẽ bị từ chối trước khi tới dịch vụ. Test case cần xác định đang xác minh giới hạn nào và quan sát kết quả ở đúng lớp.

Cần làm rõ:

- Giới hạn có tính header hay chỉ body?
- Có tính multipart boundary không?
- Có tính phần metadata hay phần dữ liệu nhị phân?
- Có áp dụng cho dữ liệu sau giải nén không?
- Thành phần nào chịu trách nhiệm trả lỗi?
- Lỗi có cấu trúc và mã trạng thái nào theo hợp đồng?

Nếu gateway từ chối trước parser, không nên kỳ vọng ứng dụng trả thông báo lỗi schema riêng.

## 4. Phân lớp theo độ sâu và kích thước

Phân lớp tương đương giúp xác định các nhóm dữ liệu có hành vi dự kiến giống nhau. Với cấu trúc lồng nhau, cần phân lớp độc lập cho độ sâu, kích thước và các giới hạn cấu trúc khác.

### 4.1. Lớp độ sâu

Giả sử giới hạn độ sâu tối đa là 5:

| ID lớp | Miền độ sâu | Loại | Hành vi mong đợi |
|---|---|---|---|
| EP-DEPTH-01 | Từ 1 đến 5 | Hợp lệ | Có thể tiếp tục xác thực schema và nghiệp vụ |
| EP-DEPTH-02 | Lớn hơn 5 | Không hợp lệ | Từ chối do vượt độ sâu |

Có thể bổ sung lớp dữ liệu rỗng hoặc cấu trúc gốc nếu hợp đồng cho phép hoặc yêu cầu xử lý riêng.

### 4.2. Lớp kích thước

Giả sử body tối đa 64 KiB:

| ID lớp | Miền kích thước | Loại | Hành vi mong đợi |
|---|---|---|---|
| EP-SIZE-01 | Từ 0 đến 65.536 byte | Trong giới hạn | Tiếp tục xử lý nếu nội dung hợp lệ |
| EP-SIZE-02 | Lớn hơn 65.536 byte | Vượt giới hạn | Từ chối theo quy tắc kích thước |

Nếu body rỗng không hợp lệ về nghiệp vụ, nó vẫn nằm trong giới hạn kích thước nhưng bị từ chối vì một lý do khác. Đây là ví dụ cho thấy kiểm tra giới hạn kích thước và kiểm tra schema cần được phân biệt.

### 4.3. Lớp số lượng phần tử

Một payload có thể giới hạn số phần tử trong mảng, chẳng hạn tối đa 100 dòng chi tiết. Khi đó, cần phân lớp riêng:

- Mảng rỗng.
- Một phần tử.
- Số phần tử nằm trong giới hạn.
- Đúng số phần tử tối đa.
- Vượt giới hạn.
- Phần tử trùng lặp nếu có quy tắc duy nhất.

Một payload nông nhưng có hàng nghìn phần tử có thể gây tải xử lý lớn dù độ sâu thấp. Hãy kiểm tra số phần tử và tổng kích thước body riêng.

## 5. Thiết kế test case ở biên độ sâu

Để kiểm tra độ sâu, cần tạo payload có cấu trúc biết trước và có thể chứng minh được độ sâu. Không nên chỉ dùng một chuỗi JSON dài hoặc một payload có nhiều trường ngang hàng.

Giả sử quy ước đối tượng gốc là độ sâu 1, mỗi đối tượng hoặc mảng con tăng 1, giá trị nguyên thủy không tăng độ sâu, giới hạn là 4.

### 5.1. Dữ liệu minh họa

Độ sâu 3:

~~~json
{
  "a": {
    "b": {
      "value": "ok"
    }
  }
}
~~~

Độ sâu 4:

~~~json
{
  "a": {
    "b": {
      "c": {
        "value": "ok"
      }
    }
  }
}
~~~

Độ sâu 5:

~~~json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "value": "too-deep"
        }
      }
    }
  }
}
~~~

Theo quy ước minh họa, payload đầu tiên nằm dưới giới hạn, payload thứ hai đúng giới hạn và payload thứ ba vượt giới hạn. Trong test thực tế, hãy dùng cùng cấu trúc và chỉ thay đổi số cấp để cô lập nguyên nhân.

### 5.2. Bảng test độ sâu

| Test case | Độ sâu thực tế | Các điều kiện khác | Kết quả mong đợi |
|---|---:|---|---|
| TC-DEPTH-01 | 3 | Schema hợp lệ, kích thước nhỏ | Chấp nhận |
| TC-DEPTH-02 | 4 | Schema hợp lệ, kích thước nhỏ | Chấp nhận tại biên |
| TC-DEPTH-03 | 5 | Schema hợp lệ, kích thước nhỏ | Từ chối do vượt độ sâu |
| TC-DEPTH-04 | 4 | Có một trường sai kiểu | Từ chối theo schema |
| TC-DEPTH-05 | 5 | Payload đồng thời vượt kích thước | Kiểm tra giới hạn được áp dụng theo hợp đồng |

TC-DEPTH-05 là trường hợp có nhiều lỗi cùng lúc. Không nên giả định hệ thống phải báo độ sâu hay kích thước trước nếu thứ tự kiểm tra chưa được quy định. Nếu mục tiêu là xác minh riêng giới hạn độ sâu, hãy giữ kích thước payload dưới ngưỡng.

### 5.3. Độ sâu khác nhau giữa các nhánh

Một payload có thể có nhiều nhánh với độ sâu khác nhau. Hệ thống thường cần kiểm tra nhánh sâu nhất, nhưng quy tắc cụ thể phải được xác định.

Ví dụ:

~~~json
{
  "profile": {
    "name": "An"
  },
  "settings": {
    "notifications": {
      "email": {
        "enabled": true
      }
    }
  }
}
~~~

Nhánh settings.notifications.email sâu hơn nhánh profile.name. Test case cần đặt nhánh sâu nhất đúng tại giới hạn, rồi thêm một cấp vào riêng nhánh đó để kiểm tra vượt giới hạn. Các nhánh khác nên giữ nguyên để kết quả có thể quy về một nguyên nhân.

## 6. Thiết kế test case ở biên kích thước

Kích thước payload nên được tạo theo byte và kiểm tra bằng cùng cách mã hóa mà hệ thống dùng. Với JSON UTF-8, có thể tính số byte sau khi serialize đúng request body.

Các trường hợp cần xem xét:

- Payload nhỏ hơn giới hạn một byte.
- Payload đúng bằng giới hạn.
- Payload lớn hơn giới hạn một byte.
- Payload có nhiều ký tự đa byte.
- Payload có nhiều khoảng trắng hoặc định dạng khác nhau nếu parser giữ nguyên byte truyền.
- Payload sau Base64 hoặc nén.
- Payload có kích thước tăng do tên trường hoặc metadata.
- Payload chứa mảng lớn với phần tử lặp.

### 6.1. Ví dụ test case kích thước chính xác

**TC-SIZE-02 — Chấp nhận request body đúng 64 KiB**

- **Yêu cầu liên quan:** Request body không vượt quá 65.536 byte, bao gồm đúng giới hạn.
- **Tiền điều kiện:** API hoạt động; payload được tạo theo schema hợp lệ; không có giới hạn thấp hơn ở môi trường test.
- **Dữ liệu:** JSON body sau khi mã hóa UTF-8 có đúng 65.536 byte.
- **Bước thực hiện:** Gửi request với body đã chuẩn bị và ghi nhận số byte thực tế gửi đi.
- **Kết quả mong đợi:** Request vượt qua bước kiểm tra kích thước; kết quả nghiệp vụ phụ thuộc nội dung hợp lệ; không bị từ chối do vượt giới hạn.
- **Bằng chứng:** Kích thước body ở phía client hoặc proxy, phản hồi API và log xử lý tương ứng.

Một payload đúng kích thước nhưng sai schema có thể vẫn bị từ chối. Để cô lập giới hạn kích thước, cần đảm bảo nội dung cũng hợp lệ theo các quy tắc khác.

### 6.2. Unicode và kích thước byte

Giả sử một trường description có giới hạn body theo byte. Hãy tạo hai payload có cùng số ký tự nhưng khác thành phần Unicode, sau đó đo kích thước UTF-8 thực tế.

Test cần xác minh:

- Hệ thống đếm byte theo cách được đặc tả.
- Ký tự đa byte không bị cắt giữa một chuỗi mã hóa.
- Payload vượt giới hạn bị từ chối an toàn.
- Dữ liệu được lưu và đọc lại không bị mất hoặc biến dạng khi nằm trong giới hạn.

Nếu yêu cầu giới hạn số ký tự, không nên dùng kết quả đo byte để kết luận. Hai quy tắc cần test riêng.

## 7. Kết hợp độ sâu, kích thước và số lượng phần tử

Một payload có thể đồng thời chạm nhiều giới hạn. Ví dụ, API nhập dữ liệu nhóm có các quy tắc:

- Độ sâu tối đa là 5.
- Mỗi mảng tối đa 100 phần tử.
- Toàn bộ body tối đa 64 KiB.
- Mỗi trường name không vượt 80 ký tự.

Một payload có thể thỏa giới hạn độ sâu nhưng vượt số phần tử; hoặc nằm trong số phần tử nhưng vượt kích thước do các chuỗi dài. Do đó, cần kiểm tra từng chiều riêng rồi mới thiết kế các tổ hợp có rủi ro.

| Test case | Độ sâu | Số phần tử lớn nhất | Kích thước body | Mục tiêu |
|---|---:|---:|---:|---|
| TC-MULTI-01 | 4 | 10 | Nhỏ hơn 64 KiB | Trường hợp hợp lệ thông thường |
| TC-MULTI-02 | 5 | 10 | Nhỏ hơn 64 KiB | Đúng biên độ sâu |
| TC-MULTI-03 | 6 | 10 | Nhỏ hơn 64 KiB | Vượt độ sâu |
| TC-MULTI-04 | 4 | 100 | Nhỏ hơn 64 KiB | Đúng biên số phần tử |
| TC-MULTI-05 | 4 | 101 | Nhỏ hơn 64 KiB | Vượt số phần tử |
| TC-MULTI-06 | 4 | 10 | 65.536 byte | Đúng biên kích thước |
| TC-MULTI-07 | 4 | 10 | 65.537 byte | Vượt kích thước |

Các con số trong bảng là giả định minh họa và cần điều chỉnh theo yêu cầu. Mỗi test riêng nên giữ các giới hạn khác trong vùng hợp lệ để cô lập nguyên nhân.

### 7.1. Khi nào cần kiểm tra tổ hợp?

Cần kiểm tra tổ hợp khi có lý do cho rằng các giới hạn tương tác, ví dụ:

- Parser có thể xử lý payload sâu kém hơn khi payload cũng lớn.
- Số lượng phần tử lớn làm tăng tổng độ sâu hoặc tổng số nút.
- Nhiều trường dài làm body vượt giới hạn dù từng trường riêng lẻ hợp lệ.
- Gateway và dịch vụ ứng dụng có giới hạn khác nhau.
- Quá trình giải nén làm tăng mạnh kích thước dữ liệu.
- Xử lý dữ liệu lớn có thể gây timeout hoặc lỗi bộ nhớ.

Không cần tạo mọi tổ hợp giữa mọi giá trị. Hãy chọn tổ hợp dựa trên kiến trúc, phụ thuộc dữ liệu, lịch sử lỗi và mức ảnh hưởng nếu lỗi xảy ra.

## 8. Kiểm tra dữ liệu lồng nhau hợp lệ và không hợp lệ

Ngoài độ sâu và kích thước, cần kiểm tra cấu trúc của từng cấp.

### 8.1. Trường bắt buộc ở cấp con

Ví dụ schema yêu cầu mỗi phần tử sessions có date và room:

~~~json
{
  "sessions": [
    {
      "date": "2026-12-15",
      "room": {
        "building": "A",
        "number": "204"
      }
    }
  ]
}
~~~

Các trường hợp có thể gồm:

- Đủ mọi trường bắt buộc.
- Thiếu date.
- Thiếu toàn bộ room.
- room là null.
- room là chuỗi thay vì đối tượng.
- sessions là đối tượng thay vì mảng.
- Một phần tử trong mảng sai schema trong khi các phần tử khác hợp lệ.

Cần xác định hệ thống từ chối toàn bộ payload hay chấp nhận từng phần. Không tự giả định xử lý một phần nếu hợp đồng không cho phép.

### 8.2. Trường thừa và trường không được hỗ trợ

Khi payload có trường không nằm trong schema, hệ thống có thể:

- Từ chối request.
- Bỏ qua trường thừa.
- Giữ trường trong dữ liệu mở rộng.
- Chuyển trường cho thành phần khác xử lý.

Hãy kiểm tra theo hợp đồng. Đặc biệt, cần kiểm tra trường thừa ở cấp lồng sâu, vì một bộ xác thực có thể xử lý đúng đối tượng gốc nhưng bỏ qua schema ở một cấp con.

### 8.3. Null, thiếu và mảng rỗng

Các biểu diễn sau có thể mang nghĩa khác nhau:

~~~json
{
  "profile": {}
}
~~~

~~~json
{
  "profile": {
    "address": null
  }
}
~~~

~~~json
{
  "profile": {
    "address": ""
  }
}
~~~

~~~json
{
  "profile": {
    "addresses": []
  }
}
~~~

Trường bị thiếu có thể có nghĩa chưa cung cấp; null có thể có nghĩa không có giá trị; chuỗi rỗng là một giá trị văn bản; mảng rỗng có nghĩa danh sách không có phần tử. Test case cần xác minh đúng cách hiểu của nghiệp vụ và API.

## 9. Kiểm tra cấu trúc đệ quy và tham chiếu vòng

Một số mô hình dữ liệu cho phép cấu trúc đệ quy, nghĩa là một đối tượng có thể chứa đối tượng cùng loại. Ví dụ, một danh mục có thể chứa danh mục con, hoặc một bình luận có thể có câu trả lời lồng nhau.

Ví dụ:

~~~json
{
  "id": "CAT-01",
  "children": [
    {
      "id": "CAT-02",
      "children": [
        {
          "id": "CAT-03",
          "children": []
        }
      ]
    }
  ]
}
~~~

Với cấu trúc đệ quy, cần xác định độ sâu tối đa và điều kiện dừng. Nếu không có giới hạn, dữ liệu quá sâu có thể làm parser hoặc logic đệ quy xử lý quá lâu hoặc vượt giới hạn tài nguyên.

Cần kiểm tra:

- Cấu trúc đệ quy ở độ sâu cho phép.
- Cấu trúc sâu hơn giới hạn.
- Nhánh rỗng ở vị trí hợp lệ.
- Một nút có nhiều nút con.
- Dữ liệu có quan hệ cha-con sai hoặc tham chiếu đến nút không tồn tại.
- Cấu trúc có chu trình nếu mô hình dữ liệu hỗ trợ tham chiếu theo ID.

JSON thuần không hỗ trợ tham chiếu vòng trực tiếp giữa object trong văn bản; nhưng ứng dụng có thể biểu diễn quan hệ bằng ID. Nếu nghiệp vụ yêu cầu cây không có chu trình, cần kiểm tra dữ liệu tham chiếu tạo thành vòng. Nếu mô hình cho phép đồ thị có chu trình, không được áp dụng quy tắc cây một cách tùy tiện.

### 9.1. Ví dụ kiểm tra cây danh mục

Giả sử danh mục cho phép tối đa 4 cấp và mỗi nút có thể có nhiều danh mục con:

| Test case | Cấu trúc | Kết quả mong đợi |
|---|---|---|
| TC-TREE-01 | Cây 3 cấp | Chấp nhận |
| TC-TREE-02 | Cây 4 cấp | Chấp nhận tại biên |
| TC-TREE-03 | Cây 5 cấp | Từ chối do vượt độ sâu |
| TC-TREE-04 | Nút lá có children rỗng | Chấp nhận nếu mảng rỗng hợp lệ |
| TC-TREE-05 | Nút con tham chiếu cha tạo chu trình | Từ chối nếu quy tắc yêu cầu cây không chu trình |
| TC-TREE-06 | Một nút có nhiều con trong giới hạn | Chấp nhận |

## 10. Kết quả mong đợi khi dữ liệu vượt giới hạn

Khi payload vượt độ sâu, kích thước hoặc số lượng phần tử, test case cần xác minh cả phản hồi lẫn tác động dữ liệu.

Những điều cần xác minh:

- Request bị từ chối ở lớp chịu trách nhiệm theo hợp đồng.
- Mã trạng thái hoặc mã lỗi đúng theo API.
- Nội dung lỗi chỉ ra loại giới hạn phù hợp nếu hợp đồng quy định.
- Không tạo bản ghi nghiệp vụ một phần ngoài ý muốn.
- Không thay đổi trạng thái hoặc tài nguyên nếu request không được chấp nhận.
- Log hoặc mã tương quan đủ để truy vết mà không làm lộ dữ liệu nhạy cảm.
- Hệ thống tiếp tục xử lý request hợp lệ sau khi từ chối payload vượt giới hạn.

Không nên kỳ vọng một thông báo lỗi chi tiết giống nhau ở mọi lớp. Gateway có thể trả lỗi kích thước trước khi ứng dụng phân tích JSON; parser có thể trả lỗi độ sâu trước khi schema validator chạy. Test cần biết thành phần nào được kiểm tra.

### 10.1. Từ chối toàn bộ hay xử lý một phần?

Nếu request chứa một mảng gồm nhiều phần tử và một phần tử vượt giới hạn, hệ thống cần có quy tắc rõ:

- Từ chối toàn bộ request.
- Bỏ qua phần tử không hợp lệ.
- Trả kết quả riêng cho từng phần tử.
- Chấp nhận phần hợp lệ và ghi nhận phần lỗi.

Đây là quyết định nghiệp vụ và hợp đồng API. Test case phải kiểm tra chính xác số bản ghi được tạo, dữ liệu bị bỏ qua và phản hồi tương ứng. Không suy luận từ việc một phần tử hợp lệ rằng cả request phải được chấp nhận.

## 11. Viết test case có thể tái hiện

Một test case cho dữ liệu lồng nhau cần mô tả cấu trúc, quy ước đếm và cách đo kích thước. Các trường nên có:

| Thành phần | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Requirement ID | Yêu cầu hoặc schema nguồn |
| Thuộc tính kiểm tra | Độ sâu, kích thước, số phần tử hoặc cấu trúc |
| Quy ước đo | Cách đếm cấp, byte, phần tử hoặc nút |
| Giới hạn | Giá trị tối đa hoặc tối thiểu đã xác nhận |
| Dữ liệu đầu vào | Payload cụ thể hoặc cách tạo payload xác định |
| Trạng thái ban đầu | Dữ liệu và tài nguyên cần có |
| Bước thực hiện | Gửi request hoặc nhập dữ liệu |
| Kết quả mong đợi | Chấp nhận/từ chối, mã lỗi, dữ liệu và tác động |
| Bằng chứng | Kích thước thực, độ sâu, phản hồi, bản ghi và log |
| Liên kết | ID lớp tương đương và test case biên liên quan |

### 11.1. Ví dụ test case độ sâu tối đa

**TC-DEPTH-02 — Chấp nhận payload có độ sâu đúng giới hạn**

- **Yêu cầu liên quan:** API chấp nhận cấu trúc lồng nhau có độ sâu tối đa 5.
- **Quy ước đo:** đối tượng gốc là cấp 1; mỗi đối tượng hoặc mảng con tăng một cấp; giá trị nguyên thủy không tăng cấp.
- **Tiền điều kiện:** API hoạt động; payload có cấu trúc và kiểu dữ liệu hợp lệ; kích thước body nhỏ hơn giới hạn.
- **Dữ liệu:** Payload có nhánh sâu nhất đúng 5 cấp.
- **Bước thực hiện:** Gửi payload và truy vấn kết quả xử lý.
- **Kết quả mong đợi:** Payload vượt qua kiểm tra độ sâu; hệ thống tiếp tục xác thực schema và nghiệp vụ; nếu mọi điều kiện khác đạt, request được xử lý thành công.
- **Bằng chứng:** Payload đã gửi, kết quả đo độ sâu, phản hồi API và dữ liệu được lưu hoặc trả về.

### 11.2. Ví dụ test case vượt kích thước tối đa

**TC-SIZE-03 — Từ chối payload lớn hơn giới hạn một byte**

- **Yêu cầu liên quan:** Request body tối đa 65.536 byte.
- **Quy ước đo:** số byte của body thực tế sau khi mã hóa UTF-8, trước nén truyền tải nếu hợp đồng quy định như vậy.
- **Tiền điều kiện:** Nội dung JSON hợp lệ; độ sâu và số phần tử nằm trong giới hạn.
- **Dữ liệu:** Body có đúng 65.537 byte.
- **Bước thực hiện:** Gửi request và ghi nhận phản hồi từ thành phần chịu trách nhiệm kiểm tra kích thước.
- **Kết quả mong đợi:** Request bị từ chối do vượt giới hạn; không tạo bản ghi nghiệp vụ hoặc thay đổi tài nguyên; phản hồi tuân thủ hợp đồng.
- **Bằng chứng:** Số byte thực gửi, phản hồi, trạng thái dữ liệu sau request và log có mã tương quan.

## 12. Quy trình thiết kế kiểm thử dữ liệu lồng nhau

Có thể áp dụng quy trình sau:

1. **Thu thập hợp đồng dữ liệu:** đọc schema, đặc tả API, quy tắc nghiệp vụ và cấu hình giới hạn có thẩm quyền.
2. **Vẽ hoặc mô tả cấu trúc:** xác định đối tượng gốc, các nhánh, mảng, trường con và quan hệ đệ quy.
3. **Xác nhận cách đo:** định nghĩa độ sâu, kích thước byte, số phần tử và lớp dữ liệu được tính.
4. **Xác định các giới hạn:** ghi giá trị tối đa, việc bao gồm biên và thành phần chịu trách nhiệm.
5. **Phân lớp dữ liệu:** tạo lớp hợp lệ, vượt giới hạn và các trường hợp thiếu/sai cấu trúc.
6. **Chọn giá trị biên:** tạo dữ liệu ngay dưới, đúng tại và ngay trên giới hạn.
7. **Cô lập từng chiều:** giữ các giới hạn khác trong vùng hợp lệ khi kiểm tra một giới hạn cụ thể.
8. **Thiết kế tổ hợp rủi ro:** kiểm tra payload sâu và lớn, nhiều phần tử hoặc dữ liệu sau biến đổi khi có căn cứ.
9. **Viết test case:** ghi payload, quy ước đo, bước thực hiện, kết quả và bằng chứng.
10. **Truy vết và rà soát:** liên kết test với yêu cầu, schema, lớp dữ liệu và rủi ro; cập nhật khi giới hạn thay đổi.

### 12.1. Checklist trước khi thực thi

- Đã xác định cấu trúc dữ liệu và các nhánh lồng nhau chưa?
- Quy ước đếm độ sâu đã rõ chưa?
- Đã phân biệt độ sâu, số phần tử và kích thước payload chưa?
- Đơn vị kích thước và điểm đo đã được xác nhận chưa?
- Đã có dữ liệu ngay dưới, đúng tại và ngay trên từng giới hạn chưa?
- Payload có đúng cú pháp và schema khi mục tiêu là kiểm tra giới hạn không?
- Các giới hạn khác có được giữ trong vùng hợp lệ để cô lập nguyên nhân không?
- Đã kiểm tra null, thiếu, rỗng và sai kiểu ở cấp con chưa?
- Đã xác minh không có dữ liệu hoặc tác động một phần khi request bị từ chối chưa?
- Test case có ghi bằng chứng đo và liên kết yêu cầu không?

## 13. Đánh giá độ bao phủ

Độ bao phủ dữ liệu lồng nhau không nên chỉ dựa vào số lượng payload đã gửi. Hãy xác định rõ các chiều đã được kiểm tra:

- **Độ bao phủ cấu trúc:** các dạng đối tượng, mảng và tổ hợp lồng nhau quan trọng đã có đại diện.
- **Độ bao phủ độ sâu:** các mức dưới, đúng tại và vượt giới hạn đã được kiểm tra.
- **Độ bao phủ kích thước:** payload nhỏ, sát giới hạn, đúng giới hạn và vượt giới hạn đã được kiểm tra.
- **Độ bao phủ số lượng:** mảng rỗng, một phần tử, số lượng tối đa và vượt tối đa đã được kiểm tra.
- **Độ bao phủ schema:** trường bắt buộc, trường thừa, null, thiếu và sai kiểu ở cấp con đã được xem xét.
- **Độ bao phủ tổ hợp:** các tương tác giữa độ sâu, kích thước và số phần tử có rủi ro đã được kiểm tra.
- **Độ bao phủ kết quả:** cả chấp nhận, từ chối và tác động dữ liệu sau xử lý đã được xác minh.

Một payload có thể đồng thời bao phủ nhiều chiều, nhưng cần ghi rõ mục tiêu của test. Không tính một giới hạn là đã bao phủ chỉ vì payload vô tình chạm tới nó; phải có kỳ vọng và bằng chứng tương ứng.

## 14. Những sai sót thường gặp

**Đồng nhất độ sâu với kích thước:** Payload nhỏ có thể rất sâu; payload lớn có thể rất nông. Hãy thiết kế test độc lập cho từng giới hạn.

**Không định nghĩa cách đếm độ sâu:** Gốc là cấp 0 hay cấp 1 có thể làm test sai ngay tại biên. Hãy ghi rõ quy ước trong yêu cầu và test case.

**Đếm ký tự thay cho byte:** Unicode và mã hóa có thể làm kích thước truyền khác số ký tự. Hãy đo body thực tế theo định dạng và lớp được quy định.

**Chỉ kiểm tra đối tượng gốc:** Schema ở cấp con có thể bị bỏ qua. Hãy kiểm tra trường bắt buộc, sai kiểu và trường thừa ở các nhánh lồng nhau.

**Chỉ kiểm tra từng phần tử mà bỏ qua giới hạn tổng:** Mỗi phần tử có thể hợp lệ nhưng toàn mảng hoặc toàn request vượt giới hạn. Hãy kiểm tra cả giới hạn cục bộ và tổng thể.

**Dùng payload sai schema để kiểm tra giới hạn:** Nếu payload đồng thời có nhiều lỗi, không thể biết hệ thống từ chối vì nguyên nhân nào. Hãy giữ các điều kiện khác hợp lệ khi kiểm tra một giới hạn.

**Không kiểm tra dữ liệu sau khi từ chối:** Một request bị từ chối vẫn có thể để lại bản ghi hoặc tác động một phần. Hãy xác minh trạng thái sau xử lý.

**Bỏ qua cấu trúc đệ quy:** Một cây có thể sâu hơn dự kiến hoặc tạo chu trình qua tham chiếu ID. Hãy kiểm tra theo quy tắc của mô hình dữ liệu.

**Không cập nhật khi schema thay đổi:** Thêm cấp lồng, tăng số phần tử hoặc thay đổi giới hạn body có thể làm test cũ không còn đúng. Hãy rà soát lại lớp, dữ liệu và kết quả mong đợi.

## Kết luận

Thiết kế kiểm thử cho dữ liệu lồng nhau cần xem xét đồng thời cấu trúc, độ sâu, số lượng phần tử và kích thước payload. Người kiểm thử phải xác định quy ước đếm, đơn vị đo, giới hạn bao gồm biên và thành phần chịu trách nhiệm xử lý; tạo dữ liệu ngay dưới, đúng tại và ngay trên mỗi giới hạn; đồng thời kiểm tra schema ở các cấp con và tác động sau khi từ chối. Khi test case có payload tái hiện được, bằng chứng đo rõ ràng và liên kết với yêu cầu nguồn, nhóm có thể đánh giá độ bao phủ có ý nghĩa và phát hiện lỗi xử lý dữ liệu vượt giới hạn.
