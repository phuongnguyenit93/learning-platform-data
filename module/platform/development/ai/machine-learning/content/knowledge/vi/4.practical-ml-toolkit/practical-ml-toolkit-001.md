# Chuẩn bị môi trường Python và quản lý phụ thuộc dự án

Trong một dự án AI và học máy (Machine Learning — ML), việc huấn luyện mô hình chỉ có ý nghĩa khi người khác có thể chạy lại mã nguồn trong một môi trường được xác định rõ. Một mô hình phân loại có thể hoạt động trên máy của người phát triển nhưng lỗi khi chạy trên máy đồng đội vì khác phiên bản Python, thiếu thư viện hoặc notebook đang sử dụng một môi trường khác.

Bài này xây dựng môi trường thực hành cho **ML cổ điển** bằng Python, tập trung vào chu trình: tạo môi trường độc lập → cài phụ thuộc → kiểm tra môi trường → ghi nhận phiên bản → tái tạo trên máy khác → cập nhật có kiểm soát. Đây là nền tảng để chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và đánh giá khả năng khái quát hóa một cách đáng tin cậy.

## 1. Mục tiêu và những thành phần cần phân biệt

Sau bài học, người học có thể:

1. Kiểm tra phiên bản Python và đường dẫn trình thông dịch đang thực thi.
2. Tạo một **virtual environment** (`venv`) riêng cho dự án trên Windows, macOS hoặc Linux.
3. Cài đặt thư viện bằng `pip` đúng vào môi trường đang dùng, kể cả khi chạy Jupyter Notebook.
4. Phân biệt thư viện phụ thuộc trực tiếp và phụ thuộc gián tiếp; lưu cách tái tạo môi trường.
5. Kiểm tra cài đặt bằng một ví dụ phân loại nhỏ với `scikit-learn`.
6. Nhận diện các lỗi thường gặp về phiên bản, môi trường và khả năng tái lập thí nghiệm.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Trình thông dịch Python** | Chạy mã Python; phiên bản quyết định những gói nào có thể cài | Python 3.x |
| **Môi trường ảo (`venv`)** | Tách các gói cài cho một dự án khỏi những dự án khác | `.venv/` nằm trong thư mục dự án |
| **Trình quản lý gói (`pip`)** | Tải và cài các gói phù hợp với Python đang chọn | `python -m pip install pandas` |
| **Phụ thuộc trực tiếp** | Gói mà mã dự án sử dụng hoặc chủ động yêu cầu | `numpy`, `pandas`, `scikit-learn` |
| **Phụ thuộc gián tiếp** | Gói được cài vì một phụ thuộc khác cần nó | `scipy` có thể được cài theo yêu cầu của `scikit-learn` |
| **Tệp khai báo phụ thuộc** | Nêu những gói dự án cần | `requirements.in` hoặc `pyproject.toml` |
| **Tệp khóa phiên bản** | Lưu các phiên bản đã được giải quyết để tái tạo môi trường có kiểm soát hơn | `requirements-lock.txt` được công cụ tạo |
| **Notebook kernel** | Tiến trình Python thực thi các ô trong notebook | Kernel của môi trường `.venv` |

**Điểm quan trọng:** Cài Python, tạo môi trường ảo và cài gói là ba thao tác riêng. Việc một lệnh `python` chạy được không bảo đảm notebook hoặc một lệnh `pip` khác đang dùng cùng trình thông dịch đó.

## 2. Chọn Python và xác minh trình thông dịch

Chọn một phiên bản Python 3 mà các thư viện dự kiến dùng **đều hỗ trợ**. Với dự án nhóm, nên thống nhất cả phiên bản chính/phụ (ví dụ dạng `3.x`) và ghi lại trong tài liệu thiết lập. Không mặc định rằng Python mới nhất sẽ tương thích với mọi bản thư viện ML, đặc biệt khi dùng các gói có thành phần biên dịch.

Trên macOS/Linux, kiểm tra trong terminal:

```bash
python3 --version
python3 -m pip --version
command -v python3
```

Trên Windows PowerShell, khi đã cài Python và trình khởi chạy `py`:

```powershell
py -3 --version
py -3 -m pip --version
py -0p
```

Lệnh `py -0p` liệt kê các bản Python mà Python Launcher nhận biết; nếu máy không có launcher, có thể dùng `python --version` và `Get-Command python`. Một số hệ điều hành hoặc cách cài Python không tạo sẵn `pip`; khi đó cần hoàn tất cài đặt Python và công cụ đóng gói trước khi đi tiếp.

Với **dự án mới**, ưu tiên Python từ nguồn cài đặt được tin cậy. Ghi phiên bản thực tế đã chọn, thay vì sao chép cứng một số phiên bản từ hướng dẫn mà chưa kiểm tra khả năng tương thích. Nếu dùng máy của tổ chức, tuân theo cách cài đặt và chính sách quyền hạn của tổ chức.

## 3. Tạo môi trường ảo riêng cho dự án

Một dự án dự đoán nguy cơ ngừng học có thể đặt trong thư mục minh họa `student-risk-ml/`. Tên thư mục không ảnh hưởng tới cách `venv` vận hành; hãy thay bằng thư mục dự án thật khi thực hành.

### 3.1. Windows PowerShell

Trong thư mục dự án:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
```

Nếu không có `py`, thay dòng đầu bằng `python -m venv .venv` sau khi kiểm tra `python` đang trỏ đúng bản mong muốn. Khi kích hoạt thành công, terminal thường hiển thị tiền tố `(.venv)`; dấu hiệu này tiện dùng nhưng **kiểm tra đường dẫn trình thông dịch** mới là xác minh đáng tin cậy:

```powershell
python -c "import sys; print(sys.executable)"
```

Đường dẫn in ra phải trỏ đến `...\.venv\Scripts\python.exe` của dự án. Nếu PowerShell chặn script kích hoạt theo chính sách thực thi, **không cần thay đổi chính sách cho toàn máy**: gọi thẳng Python trong môi trường ảo, ví dụ:

```powershell
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip install numpy
```

Trong Windows Command Prompt (`cmd.exe`), lệnh kích hoạt tương ứng là `.venv\Scripts\activate.bat`; đây **không** phải cú pháp PowerShell.

### 3.2. macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
python -m pip --version
python -c "import sys; print(sys.executable)"
```

Đường dẫn trình thông dịch sẽ thuộc `.venv/bin/python`. Trên một số bản Linux, có thể cần cài gói hỗ trợ `venv` cho bản Python đang dùng bằng cơ chế quản lý gói của hệ điều hành.

Khi làm việc xong, chạy `deactivate` trong terminal đã kích hoạt. Mỗi terminal mới cần kích hoạt lại môi trường hoặc gọi trực tiếp trình thông dịch trong `.venv`. **Không chuyển thư mục `.venv` giữa các máy**: môi trường ảo chứa đường dẫn và tệp phụ thuộc nền tảng; hãy tạo lại từ khai báo và tệp khóa phụ thuộc.

### 3.3. Một cấu trúc dự án dễ bảo trì

```text
student-risk-ml/
├── .venv/                    # Môi trường cá nhân, không đưa vào Git
├── data/                     # Dữ liệu dùng cho thực nghiệm theo quy định dự án
├── notebooks/                # Khám phá dữ liệu và thử nghiệm
├── src/                      # Hàm chuẩn bị dữ liệu, đặc trưng, huấn luyện
├── tests/                    # Kiểm tra những hành vi quan trọng
├── requirements.in           # Phụ thuộc trực tiếp do nhóm duy trì
├── requirements-lock.txt     # Phiên bản đã giải quyết để tái lập
└── README.md                 # Cách thiết lập và chạy dự án
```

Ví dụ `.gitignore` có thể gồm:

```gitignore
.venv/
__pycache__/
*.py[cod]
.ipynb_checkpoints/
.env
```

Không đưa mật khẩu, khóa truy cập, tệp `.env` chứa bí mật hay dữ liệu riêng tư vào Git. Quyết định lưu và chia sẻ dữ liệu huấn luyện cần dựa trên quyền sử dụng dữ liệu, dung lượng và quy định dự án; **không tự động đưa dữ liệu lớn hoặc nhạy cảm vào kho mã nguồn**.

## 4. Cài bộ thư viện thực hành ML cổ điển

Bộ công cụ nhỏ cho phần lớn ví dụ học máy bảng dữ liệu:

| Thư viện | Dùng cho | Ví dụ |
| --- | --- | --- |
| `numpy` | Mảng nhiều chiều và phép toán số | Biểu diễn ma trận đặc trưng \(X\) |
| `pandas` | Đọc, làm sạch và biến đổi dữ liệu dạng bảng | `DataFrame`, lọc giá trị thiếu |
| `scikit-learn` | Tiền xử lý, chia tập, mô hình cổ điển, chỉ số đánh giá | `train_test_split`, `Pipeline`, `LogisticRegression` |
| `matplotlib` | Trực quan hóa phân phối và kết quả | Histogram, biểu đồ sai số |
| `jupyterlab` *(tùy chọn)* | Làm việc tương tác với notebook | Thử nghiệm, ghi chép kết quả |

Trong môi trường ảo **đã được chọn đúng**, có thể cài để khám phá ban đầu:

```bash
python -m pip install numpy pandas scikit-learn matplotlib
```

Nếu cần notebook, bổ sung:

```bash
python -m pip install jupyterlab ipykernel
```

Ưu tiên cú pháp **`python -m pip`**: nó gọi `pip` gắn với chính trình thông dịch `python` đang chọn, giảm nguy cơ cài nhầm sang môi trường khác. `pip install` không có tiền tố có thể chạy một bản `pip` khác được tìm thấy trên `PATH`.

Lệnh cài nhanh trên dùng để thử nghiệm. Với dự án cần cộng tác hoặc chạy lại về sau, cần ghi nhận các gói và phiên bản theo quy trình ở phần tiếp theo.

## 5. Khai báo và khóa phụ thuộc để tái tạo môi trường

### 5.1. Phụ thuộc trực tiếp khác phụ thuộc gián tiếp

Nếu mã nguồn nhập `pandas` và `scikit-learn`, đó là **phụ thuộc trực tiếp** của dự án. Để chạy được, chúng còn cần những gói phụ trợ như `numpy`, `scipy`, `joblib` hoặc `threadpoolctl`, tùy phiên bản. Các phụ thuộc gián tiếp có thể thay đổi khi nâng cấp.

Một tệp chỉ liệt kê gói trực tiếp giúp thấy **dự án chủ động phụ thuộc vào điều gì**. Một tệp khóa ghi phiên bản đã chọn của cả đồ thị phụ thuộc giúp những lần cài sau ổn định hơn.

Trong ví dụ này, dùng cách tiếp cận `requirements.in` + tệp khóa sinh bằng `pip-tools`. Đây là **một lựa chọn công cụ**, không phải yêu cầu duy nhất của Python; dự án đóng gói thành thư viện/ứng dụng cũng có thể khai báo phụ thuộc bằng `pyproject.toml` và khóa bằng công cụ tương thích.

Tạo tệp `requirements.in` với các gói trực tiếp thực sự cần:

```text
numpy
pandas
scikit-learn
matplotlib
```

Để đưa Jupyter vào dự án, có thể khai báo riêng nhóm công cụ phát triển (chẳng hạn `requirements-dev.in`), thay vì bắt mọi môi trường chạy mô hình phải cài notebook. Với dự án dài hạn, có thể thêm ràng buộc phiên bản tương thích như `scikit-learn>=1.5,<2`; khoảng phiên bản phải được kiểm tra với **Python và các thư viện thực tế của dự án**, không lấy máy móc từ ví dụ.

### 5.2. Sinh tệp phiên bản đã giải quyết

Sau khi kích hoạt `.venv`, cài công cụ và biên dịch danh sách phụ thuộc:

```bash
python -m pip install pip-tools
pip-compile --output-file requirements-lock.txt requirements.in
```

`pip-compile` giải các ràng buộc và ghi những phiên bản đã chọn vào `requirements-lock.txt`, gồm cả các phụ thuộc gián tiếp. **Không sửa thủ công** các dòng phụ thuộc gián tiếp trong tệp được sinh nếu muốn giữ một luồng cập nhật nhất quán: hãy điều chỉnh đầu vào và chạy lại công cụ.

> Trong nội dung bài này, `pip-tools` là **công cụ phụ trợ để tạo khóa**, không cần nằm trong tập thư viện chạy mô hình. Hãy ghi phiên bản công cụ quản lý phụ thuộc nếu quy trình của nhóm yêu cầu tái lập cả bước tạo khóa.

Một tệp khóa với phiên bản cố định **chưa đủ bảo đảm tái lập tuyệt đối trên mọi hệ điều hành và kiến trúc CPU**. Sự sẵn có của bản phân phối, phiên bản Python, thư viện hệ thống và cách xây dựng gói có thể khác nhau. Với môi trường triển khai cần tính xác định cao, cân nhắc khóa theo nền tảng đích, kiểm soát nguồn gói và dùng hash của bản phân phối khi phù hợp.

### 5.3. Cài lại từ tệp khóa trên máy khác

Sau khi clone hoặc sao chép mã nguồn hợp lệ, người phát triển mới tạo một `.venv` sạch **với phiên bản Python đã thống nhất**, kích hoạt nó rồi chạy:

```bash
python -m pip install -r requirements-lock.txt
python -m pip check
```

`pip check` kiểm tra xem metadata các gói đã cài có mâu thuẫn hoặc thiếu phụ thuộc được khai báo hay không. Nó **không thay thế kiểm tra import, kiểm thử nghiệp vụ hay thực thi mô hình**.

Chạy `pip install -r requirements-lock.txt` có thể không loại bỏ các gói thừa đã tồn tại trong một môi trường cũ. Để xác minh thật sự quy trình tái lập, nên kiểm tra trên **môi trường ảo mới**, thay vì chỉ cài chồng thêm các thư viện trong môi trường đã dùng lâu ngày.

### 5.4. `pip freeze` dùng khi nào?

Để chụp nhanh danh sách gói đang được cài trong môi trường đang hoạt động:

```bash
python -m pip freeze > installed-packages.txt
```

Đầu ra thường chứa **cả gói trực tiếp, gián tiếp và các gói đã cài thử nhưng không còn dùng**. Do đó, nó hữu ích để **chẩn đoán hoặc ghi lại hiện trạng**, nhưng không tự thay thế việc xác định phụ thuộc trực tiếp và tái tạo từ một môi trường sạch. Một số gói cài từ đường dẫn hoặc nguồn đặc biệt cũng có thể tạo ra bản ghi không mang tính di động.

## 6. Kiểm tra môi trường: từ import đến mô hình chạy được

Sau khi cài đặt, kiểm tra Python và thư viện ngay tại terminal sẽ chạy mã:

```bash
python -c "import sys; print(sys.executable); print(sys.version)"
python -c "import numpy, pandas, sklearn, matplotlib; print('ML imports OK')"
python -m pip check
```

Lưu ý **tên gói để cài** và **tên module khi import** có thể khác: cài `scikit-learn` nhưng import bằng `sklearn`.

Có thể kiểm tra phiên bản gói đã cài:

```bash
python -m pip show numpy pandas scikit-learn matplotlib
```

### 6.1. Ví dụ kiểm tra nhanh với bộ dữ liệu Iris

Đặt đoạn mã sau trong `smoke_test.py` của **dự án minh họa** hoặc chạy trong notebook đã chọn đúng kernel. `Iris` là bộ dữ liệu mẫu có sẵn trong `scikit-learn`; không cần tải dữ liệu bên ngoài. Mục tiêu là kiểm tra **tích hợp môi trường và quy trình ML**, không phải chứng minh một mô hình đã sẵn sàng vận hành.

```python
from sklearn.datasets import load_iris
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

# Dữ liệu có nhãn: X chứa đặc trưng, y chứa lớp hoa.
X, y = load_iris(return_X_y=True)

# Giữ tỷ lệ các lớp và tách dữ liệu kiểm tra ra trước khi học.
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Pipeline chỉ fit bộ chuẩn hóa trên tập train: tránh rò rỉ dữ liệu.
model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
model.fit(X_train, y_train)

y_pred = model.predict(X_test)
print(f"Test accuracy: {accuracy_score(y_test, y_pred):.3f}")
print("Confusion matrix:")
print(confusion_matrix(y_test, y_pred))
```

Chạy bằng:

```bash
python smoke_test.py
```

Nếu chương trình chạy đến cuối và in ra accuracy cùng ma trận nhầm lẫn, môi trường đã đáp ứng một chuỗi thao tác tối thiểu: đọc dữ liệu → chia tập → xây dựng đặc trưng chuẩn hóa → huấn luyện → dự đoán → đánh giá. **Không cần đạt một điểm số cụ thể** để xác nhận bộ thư viện có thể hoạt động; kết quả số có thể khác nhẹ khi phụ thuộc hoặc nền tảng tính toán thay đổi.

Đối với một dự án thật, bài kiểm tra nhanh này chỉ là **smoke test**. Khả năng khái quát hóa cần được đánh giá bằng dữ liệu đại diện, chia train/validation/test thích hợp, thử nhiều baseline và phân tích các trường hợp dự đoán sai.

## 7. Kết nối Jupyter Notebook với đúng môi trường

Một lỗi rất phổ biến là cài thư viện trong `.venv` ở terminal nhưng notebook đang chạy bằng kernel Python khác. Khi đó, `pip install` hiển thị thành công mà ô `import sklearn` vẫn báo `ModuleNotFoundError`.

Trong môi trường ảo, cài gói notebook nếu chưa có:

```bash
python -m pip install jupyterlab ipykernel
python -m jupyter lab
```

Khi notebook mở, chọn kernel thuộc `.venv` nếu công cụ hiển thị môi trường đó. Trong một ô notebook, kiểm tra:

```python
import sys
print(sys.executable)
```

Đường dẫn phải trỏ tới Python trong `.venv` của dự án. Nếu cần đăng ký kernel riêng để công cụ notebook nhận biết, chạy từ terminal đang dùng `.venv`:

```bash
python -m ipykernel install --user --name student-risk-ml --display-name "Python (student-risk-ml)"
```

Sau đó chọn **Python (student-risk-ml)** trong giao diện notebook. Tên kernel chỉ là nhãn hiển thị; vẫn cần kiểm tra `sys.executable` vì kernel đã đăng ký có thể trỏ tới môi trường cũ nếu dự án bị di chuyển hoặc tạo lại.

Đừng dựa vào kết quả ô notebook đã chạy từ buổi trước nếu kernel mới chưa thực thi lại các bước cần thiết. Để kiểm tra độ tái lập, hãy khởi động lại kernel và chạy lại các ô theo thứ tự phụ thuộc rõ ràng.

## 8. Quản lý thay đổi phiên bản và phụ thuộc trong nhóm

### 8.1. Vì sao không nên cập nhật tùy tiện?

Các gói ML phát triển liên tục. Một bản cập nhật có thể đổi API, cách xử lý tham số, định dạng dữ liệu, hành vi số hoặc làm một thư viện khác không còn tương thích. Với mô hình đã huấn luyện, **định dạng lưu mô hình và khả năng tải lại** cũng có thể phụ thuộc vào phiên bản thư viện; không giả định file mô hình có thể dùng an toàn ở mọi phiên bản.

Quy trình thay đổi có kiểm soát:

1. Xác định lý do cập nhật: sửa lỗi, tương thích Python, bảo mật hoặc cần tính năng mới.
2. Thay ràng buộc trong `requirements.in` nếu cần, sau đó tạo lại tệp khóa bằng đúng công cụ đã chọn.
3. Tạo môi trường sạch từ tệp khóa mới, chạy `pip check`, smoke test và những phép đánh giá quan trọng của dự án.
4. So sánh chỉ số mô hình trên bộ dữ liệu cố định và xem lại những sai khác ngoài dự kiến.
5. Đưa **cả khai báo phụ thuộc và tệp khóa đã thay đổi** vào cùng một thay đổi mã nguồn để người khác có thể tái tạo.

Với `pip-tools`, có thể yêu cầu giải lại toàn bộ các gói trong phạm vi khai báo:

```bash
pip-compile --upgrade --output-file requirements-lock.txt requirements.in
```

Hoặc chỉ yêu cầu nâng cấp một gói trong phạm vi cho phép của các ràng buộc:

```bash
pip-compile --upgrade-package scikit-learn --output-file requirements-lock.txt requirements.in
```

Các lệnh này tạo **đề xuất tệp khóa mới**; trước khi đưa vào sử dụng, vẫn cần đánh giá kết quả cài đặt và mô hình. Khi làm việc trong nhóm, thống nhất cách sinh lock để tránh các thay đổi phiên bản không chủ đích do mỗi người dùng môi trường khác nhau.

### 8.2. Các yếu tố phải ghi ngoài phiên bản gói

Để người khác tái lập thí nghiệm ML, nên ghi thêm:

| Yếu tố | Vì sao cần? |
| --- | --- |
| **Phiên bản Python** | Quyết định cú pháp, API chuẩn và khả năng cài các gói. |
| **Hệ điều hành/kiến trúc** | Có thể thay đổi binary, thư viện hệ thống và cách tính toán. |
| **Phiên bản dữ liệu** | Cùng mã nguồn nhưng dữ liệu mới có thể làm thay đổi kết quả. |
| **Mốc thời gian chia dữ liệu** | Với dữ liệu chuỗi thời gian, tránh dùng thông tin tương lai khi dự đoán quá khứ. |
| **Seed và cấu hình** | Kiểm soát các bước ngẫu nhiên như chia tập, khởi tạo hoặc lấy mẫu. |
| **Mã nguồn/commit và tham số** | Biết chính xác đặc trưng, pipeline và siêu tham số đã dùng. |
| **Chỉ số, tập đánh giá, nhật ký chạy** | So sánh công bằng các lần thí nghiệm, phân tích sai số. |

Ví dụ `random_state=42` trong `train_test_split` giúp chia tập theo một lựa chọn ngẫu nhiên có thể lặp lại trong điều kiện thích hợp. Nó **không bảo đảm kết quả giống từng bit** trên mọi máy, mọi phiên bản thư viện, mọi thuật toán song song hoặc GPU. Tái lập quy trình và tái lập chính xác từng con số là hai mức yêu cầu khác nhau.

## 9. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `python` hoặc `py` không được nhận diện | Python chưa cài hoặc không nằm trên đường dẫn tìm kiếm | Kiểm tra trình thông dịch đã cài, mở terminal mới, dùng đúng tên lệnh của hệ điều hành. |
| `ModuleNotFoundError` sau khi đã cài gói | Cài vào Python khác với Python đang chạy mã | So sánh `sys.executable` và `python -m pip --version`; cài lại bằng trình thông dịch cần dùng. |
| PowerShell chặn `Activate.ps1` | Chính sách thực thi script của PowerShell | Gọi trực tiếp `.\.venv\Scripts\python.exe` mà không cần kích hoạt. |
| `No matching distribution found` | Phiên bản Python, hệ điều hành, kiến trúc hoặc ràng buộc gói không tương thích | Xem lại phiên bản Python/gói và nguồn gói; chọn tổ hợp được hỗ trợ thay vì ép cài tùy tiện. |
| `ResolutionImpossible` khi cài | Các ràng buộc phiên bản mâu thuẫn | Xem thông tin xung đột của `pip`, điều chỉnh phụ thuộc trực tiếp, tạo lại khóa. |
| Notebook không thấy gói vừa cài | Kernel đang trỏ sang môi trường khác hoặc chưa khởi động lại | Kiểm tra `sys.executable`, chọn đúng kernel, khởi động lại kernel. |
| Máy A chạy, máy B lỗi | Khác Python, hệ điều hành, bản binary, dữ liệu hoặc biến môi trường | So sánh phiên bản và nền tảng, tạo môi trường sạch từ lock, chạy smoke test. |
| Cài mới làm kết quả mô hình đổi | Phiên bản thư viện/thuật toán, seed, dữ liệu hay thứ tự biến đổi khác | Kiểm tra các phiên bản đã khóa, nguồn dữ liệu, cách chia tập và pipeline. |

Khi chẩn đoán, nên ghi lại lệnh đang chạy, thông báo lỗi **nguyên văn**, hệ điều hành, `sys.executable`, `python --version` và `python -m pip --version`. Tránh “sửa” bằng cách cài tràn lan nhiều bản gói vào Python hệ thống hoặc dùng lệnh cần quyền quản trị khi chưa xác định nguyên nhân.

## 10. Bảo mật và độ tin cậy của phụ thuộc

Thư viện bên thứ ba là mã có thể được thực thi trên máy. Quản lý phụ thuộc vì thế còn là một phần quản lý rủi ro kỹ thuật:

- **Kiểm tra tên gói và nguồn tải** trước khi cài; tên tương tự có thể là gói không mong muốn. Ưu tiên nguồn được tổ chức phê duyệt hoặc kho gói chính thức phù hợp.
- **Không chạy lệnh cài đặt từ nguồn không tin cậy**, đặc biệt các script yêu cầu tải rồi thực thi trực tiếp.
- **Không nhúng token, mật khẩu hoặc URL chứa thông tin đăng nhập** trong mã nguồn, tệp requirements hay nhật ký chia sẻ.
- **Theo dõi thông báo bảo mật và cập nhật có kiểm soát**; khóa phiên bản giúp tái lập nhưng không tự bảo đảm phiên bản đã khóa không chứa lỗ hổng.
- **Kiểm tra phụ thuộc trong môi trường sạch** và thử các phần quan trọng của dự án sau khi thay đổi phiên bản.

Khi dùng thư viện tính toán chuyên biệt (ví dụ GPU/CUDA, trình điều khiển, bản build cho phần cứng đặc thù), một tệp requirements của `pip` có thể **không đủ** mô tả toàn bộ môi trường. Lúc này cần ghi thêm phần mềm nền tảng, trình điều khiển và cách tạo môi trường phù hợp, hoặc dùng công cụ đóng gói môi trường chuyên dụng. Với các bài thực hành ML cổ điển trên CPU, `venv` và `pip` thường là điểm bắt đầu gọn và dễ học.

## 11. Bài thực hành: tái lập môi trường và mô hình mẫu

### Yêu cầu

Hãy thực hiện trong một thư mục dự án mới, dùng đúng hệ điều hành của mình:

1. Ghi phiên bản Python và đường dẫn trình thông dịch ban đầu.
2. Tạo `.venv`, chọn đúng Python trong môi trường và xác minh đường dẫn đã thay đổi.
3. Tạo `requirements.in` với `numpy`, `pandas`, `scikit-learn`, `matplotlib`; sinh `requirements-lock.txt` bằng `pip-tools`.
4. Cài các gói theo tệp khóa vào môi trường mới và kiểm tra `python -m pip check`.
5. Chạy ví dụ Iris ở mục 6; ghi accuracy, ma trận nhầm lẫn, phiên bản Python và `scikit-learn`.
6. Giải thích vì sao kết quả ở mục 5 không đủ để kết luận mô hình hoạt động tốt trên một bộ dữ liệu thực tế khác.
7. Nếu có notebook, mở notebook và xác minh `sys.executable` trỏ đến cùng môi trường vừa cài.

### Tiêu chí tự đối chiếu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Môi trường riêng | `sys.executable` trỏ vào `.venv` của thư mục dự án. |
| Danh sách phụ thuộc | Có khai báo các gói trực tiếp và tệp khóa đã sinh. |
| Tái tạo | Có thể dùng tệp khóa để cài trên một `.venv` mới tương thích. |
| Tính nhất quán | `python -m pip check` không báo xung đột phụ thuộc theo metadata. |
| Smoke test | Ví dụ Iris chạy hết và in kết quả đánh giá. |
| Notebook (nếu dùng) | Kernel trỏ đúng Python của `.venv`. |
| Giải thích giới hạn | Nêu được ít nhất một lý do khiến kết quả kiểm tra môi trường khác chất lượng khái quát hóa của mô hình thật. |

**Câu hỏi mở rộng:** Nếu mô hình có cùng mã nguồn và `random_state` nhưng kết quả khác giữa hai máy, bạn sẽ so sánh những thông tin nào trước tiên? Một hướng kiểm tra hợp lý là đối chiếu thứ tự: dữ liệu và cách chia tập → Python, gói và nền tảng → tham số pipeline → nguồn ngẫu nhiên, tính toán song song và cách đánh giá.

## 12. Tổng kết quy trình

```mermaid
flowchart TD
    A["Chọn phiên bản Python được thư viện hỗ trợ"] --> B["Tạo .venv riêng cho dự án"]
    B --> C["Khai báo phụ thuộc trực tiếp"]
    C --> D["Giải và khóa phiên bản phụ thuộc"]
    D --> E["Cài trong môi trường sạch"]
    E --> F["Kiểm tra interpreter, import và pip check"]
    F --> G["Chạy smoke test và ghi cấu hình thí nghiệm"]
    G --> H["So sánh mô hình và phân tích sai số trên dữ liệu phù hợp"]
    H --> I{"Cần cập nhật phụ thuộc?"}
    I -- "Có" --> C
    I -- "Không" --> J["Giữ cấu hình có thể tái lập và theo dõi thay đổi"]
```

Việc thiết lập môi trường không kết thúc ở bước “cài đặt không báo lỗi”. Một dự án ML đáng tin cần biết **đang chạy Python nào, dùng những phiên bản thư viện nào, dữ liệu và tham số nào đã tạo ra kết quả, và làm sao chạy lại được quy trình đó**. Khi nền tảng kỹ thuật rõ ràng, nhóm phát triển mới có thể phân biệt lỗi môi trường với lỗi dữ liệu hoặc mô hình, so sánh các thuật toán công bằng và đánh giá khả năng khái quát hóa một cách có cơ sở.
