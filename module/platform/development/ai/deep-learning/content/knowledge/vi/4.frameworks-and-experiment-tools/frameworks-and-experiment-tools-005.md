# Tổ chức layer, model và vòng huấn luyện bằng TensorFlow hoặc Keras

Khi xây dựng một mạng nơ-ron, viết phép nhân ma trận chỉ là phần nhỏ của công việc. Một chương trình huấn luyện đáng tin cậy phải xác định **các lớp (layer)**, cách nối chúng thành **mô hình (model)**, cách đưa dữ liệu vào, cách tính loss và gradient, cách cập nhật trọng số và cách đánh giá kết quả. TensorFlow cung cấp phép toán tensor, vi phân tự động và hạ tầng thực thi; Keras cung cấp giao diện cấp cao để tổ chức các thành phần này.

Bài học nằm trong chương **Công cụ thực hành** của module **AI_DEEP_LEARNING**. Phạm vi áp dụng gồm thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**. Mục tiêu cuối cùng là xây dựng thí nghiệm có thể lặp lại để so sánh kiến trúc, biểu diễn học được và thuật toán tối ưu bằng dữ liệu thực nghiệm, thay vì chỉ chạy mô hình một lần.

> **Quy ước triển khai:** Các ví dụ sử dụng TensorFlow cùng giao diện **tf.keras**, tức Keras tích hợp với môi trường TensorFlow. Trong những môi trường sử dụng Keras độc lập, đặc biệt Keras 3 với nhiều backend, cần kiểm tra phiên bản và backend trước khi thay đổi import hoặc dùng API TensorFlow trong lớp tùy biến. Bài này giữ một hệ import nhất quán để tránh lẫn đối tượng thuộc các bản phân phối khác nhau.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt vai trò của tensor, layer, model, loss, optimizer, metric và callback.
2. Chọn giữa **Sequential**, **Functional API** và **Model subclassing** theo cấu trúc mạng cần xây dựng.
3. Tổ chức đầu vào, đầu ra, shape, dtype, tham số và tầng tùy biến sao cho Keras theo dõi trọng số đúng.
4. Tạo pipeline bằng **tf.data**; chia tập train/validation/test và tránh rò rỉ dữ liệu.
5. Huấn luyện bằng **compile() + fit()** với callback, checkpoint và đánh giá tách biệt.
6. Tự triển khai vòng huấn luyện bằng **tf.GradientTape** khi cần điều khiển đặc biệt.
7. Xử lý các lỗi thường gặp: sai shape, trùng softmax, loss không nhận logits đúng cách, trọng số không cập nhật, sai train/eval mode và báo cáo metric lệch.
8. Lập kế hoạch thí nghiệm có thể kiểm chứng khi so sánh mô hình trên nhiều loại dữ liệu.

## 2. Các thành phần trong chương trình deep learning

### 2.1. Tensor, layer và model

- **Tensor** là cấu trúc dữ liệu có shape và dtype, ví dụ batch ảnh có shape \((B,H,W,C)\).
- **Layer** nhận một hay nhiều tensor, thực hiện phép tính và có thể sở hữu trọng số cần học. Dense, Conv2D, Embedding, LayerNormalization và Dropout đều là layer.
- **Model** cũng là một layer theo nghĩa có thể được gọi trên tensor, nhưng còn đại diện cho kiến trúc hoàn chỉnh, quản lý các layer con, trọng số, lưu/khôi phục và API huấn luyện.
- **Loss** đo mức không phù hợp giữa dự đoán và mục tiêu, tạo tín hiệu cho thuật toán tối ưu.
- **Optimizer** dùng gradient để cập nhật trọng số, ví dụ SGD hoặc Adam.
- **Metric** dùng để theo dõi chất lượng như accuracy, MAE; metric có thể không khả vi và thường không được dùng làm tín hiệu cập nhật.
- **Callback** thực hiện hành động ở các thời điểm của vòng huấn luyện như lưu checkpoint, điều chỉnh learning rate hoặc dừng sớm.

~~~mermaid
flowchart LR
    DATA["Dữ liệu train"] --> PIPE["tf.data: batch, shuffle, prefetch"]
    PIPE --> MODEL["Model: các layer nối nhau"]
    MODEL --> PRED["Dự đoán"]
    PRED --> LOSS["Loss so với nhãn"]
    LOSS --> GRAD["Gradient"]
    GRAD --> OPT["Optimizer"]
    OPT -. "cập nhật weights" .-> MODEL
    MODEL --> METRICS["Metrics"]
    METRICS --> LOG["History / callbacks"]
~~~

Hai bước cần được phân biệt: **forward pass** tạo dự đoán và loss; **backward pass** tính gradient để optimizer cập nhật tham số. Validation và test thường chỉ chạy forward, không cập nhật trọng số.

### 2.2. Trọng số được quản lý ở đâu?

Một layer điển hình có:

- **Trainable weights**: ma trận kernel và bias cần tối ưu.
- **Non-trainable weights**: chẳng hạn moving mean và moving variance của BatchNormalization.
- **Trạng thái hoặc cấu hình không phải trọng số**: ví dụ dropout rate, tên layer, kiểu activation.

Keras theo dõi layer con khi chúng được gắn thành thuộc tính của Layer/Model. **Tránh tạo Dense hoặc Conv2D mới bên trong call() mỗi lần chạy**, vì trọng số có thể được khởi tạo lại, khó theo dõi hoặc vi phạm quy tắc tạo trạng thái trong chế độ thực thi đồ thị.

### 2.3. Hiểu shape trước khi thiết kế mạng

Trong TensorFlow/Keras thông dụng, trục đầu là **batch**, thường ký hiệu B hoặc None:

| Loại dữ liệu | Shape của một mẫu | Shape khi đưa vào model | Layer ví dụ |
|---|---|---|---|
| Vector đặc trưng | (F,) | (B, F) | Dense |
| Ảnh RGB, channels-last | (H, W, 3) | (B, H, W, 3) | Conv2D |
| Chuỗi thời gian đa biến | (T, F) | (B, T, F) | Conv1D, GRU, LSTM |
| Spectrogram âm thanh | (T, F, 1) | (B, T, F, 1) | Conv2D |
| Token văn bản | (T,) | (B, T) | Embedding, Transformer |
| Tập nút đồ thị | Tùy cách biểu diễn nút/cạnh | Có thể ragged, padded hoặc ghép nhiều đồ thị | Layer truyền thông điệp tùy biến |

Tùy dữ liệu, T có thể thay đổi giữa các mẫu. Nếu padding chuỗi, phải xử lý **mask** phù hợp để mô hình không học nhầm từ vị trí đệm. Đối với ảnh, cấu hình channels-last nghĩa là ba kênh màu nằm ở trục cuối. Không nên lấy một kiến trúc và chỉ thay kích thước đầu vào mà bỏ qua ý nghĩa của các trục.

## 3. Ba cách tổ chức kiến trúc bằng Keras

### 3.1. Sequential: chuỗi layer tuyến tính

Dùng Sequential khi mỗi layer chỉ nhận đầu ra của layer ngay trước và mạng có **một đường truyền chính**.

~~~python
import tensorflow as tf

keras = tf.keras
layers = keras.layers

model = keras.Sequential(
    [
        keras.Input(shape=(20,), name="features"),
        layers.Dense(64, activation="relu", name="dense_1"),
        layers.Dropout(0.2, name="dropout"),
        layers.Dense(3, name="class_logits"),
    ],
    name="mlp_classifier",
)

model.summary()
~~~

Dòng đầu Dense nhận vector 20 chiều và tạo biểu diễn 64 chiều. Dropout ngẫu nhiên bỏ một tỷ lệ activation trong quá trình train để hỗ trợ regularization. Dense cuối xuất ra **3 logits** (giá trị thực chưa chuẩn hóa), phù hợp với một loss cross-entropy có from_logits=True.

Lợi thế của Sequential là ít mã và dễ đọc. Hạn chế: không phù hợp tự nhiên với skip connection, nhiều nhánh song song, nhiều đầu vào hoặc nhiều đầu ra.

### 3.2. Functional API: đồ thị nối layer

Functional API dùng keras.Input để khai báo các tensor vào và mô tả cách layer tạo ra tensor ra. Nó phù hợp với các mạng có đường đi không tuần tự, ví dụ **kết hợp ảnh và metadata**:

~~~python
image_input = keras.Input(shape=(64, 64, 3), name="image")
metadata_input = keras.Input(shape=(8,), name="metadata")

image_features = layers.Conv2D(
    16, kernel_size=3, padding="same", activation="relu"
)(image_input)
image_features = layers.GlobalAveragePooling2D()(image_features)

joined = layers.Concatenate()([image_features, metadata_input])
hidden = layers.Dense(32, activation="relu")(joined)
logits = layers.Dense(4, name="class_logits")(hidden)

multimodal_model = keras.Model(
    inputs={"image": image_input, "metadata": metadata_input},
    outputs=logits,
    name="image_metadata_classifier",
)

multimodal_model.summary()
~~~

Đầu vào khi gọi model có thể là dictionary đúng tên:

~~~python
batch = {
    "image": tf.random.normal((5, 64, 64, 3)),
    "metadata": tf.random.normal((5, 8)),
}
scores = multimodal_model(batch)
print(scores.shape)  # (5, 4)
~~~

Với Functional API, ta cũng có thể xây hai đầu ra, chẳng hạn cùng backbone ảnh tạo nhãn loại vật thể và điểm chất lượng. Khi compile mô hình nhiều đầu ra, đặt loss tương ứng cho từng output và cân nhắc loss_weights vì mỗi nhiệm vụ có thang đo khác nhau.

### 3.3. Layer và Model subclassing: điều khiển logic tùy biến

Nếu kiến trúc có điều kiện rẽ nhánh theo dữ liệu, vòng lặp không thuận tiện để biểu diễn bằng Functional API hoặc thao tác đặc biệt trên tensor, có thể viết lớp kế thừa keras.layers.Layer hoặc keras.Model.

~~~python
class GatedDense(layers.Layer):
    def __init__(self, units, dropout_rate=0.1, **kwargs):
        super().__init__(**kwargs)
        self.units = units
        self.dropout_rate = dropout_rate
        self.value = layers.Dense(units)
        self.gate = layers.Dense(units, activation="sigmoid")
        self.dropout = layers.Dropout(dropout_rate)

    def call(self, inputs, training=None):
        gated = self.value(inputs) * self.gate(inputs)
        return self.dropout(gated, training=training)

    def get_config(self):
        config = super().get_config()
        config.update(
            {"units": self.units, "dropout_rate": self.dropout_rate}
        )
        return config


class GatedClassifier(keras.Model):
    def __init__(self, num_classes=3):
        super().__init__()
        self.block = GatedDense(64)
        self.output_layer = layers.Dense(num_classes)

    def call(self, inputs, training=None):
        x = self.block(inputs, training=training)
        return self.output_layer(x)


model = GatedClassifier(num_classes=3)
dummy = tf.zeros((2, 20))
print(model(dummy).shape)   # (2, 3)
print(len(model.trainable_variables) > 0)  # True
~~~

Trong ví dụ, hai Dense tạo trọng số khi layer được xây dựng ở lần gọi thích hợp; các **đối tượng layer** đã được khai báo trong __init__ và Keras có thể theo dõi. get_config cung cấp tham số cấu hình cho GatedDense; việc tải lại đối tượng tùy biến còn có thể cần **đăng ký serializable**, khai báo custom_objects hoặc mã xây dựng lớp, tùy định dạng lưu và phiên bản Keras.

Một quy ước an toàn là:

- Tạo layer con và khai báo trạng thái trong __init__ hoặc build() đúng cách.
- Viết phép tính forward trong call(inputs, training=None, ...).
- Chuyển cờ training cho các lớp phụ thuộc train/eval như Dropout và BatchNormalization.
- Chỉ ghi đè train_step() khi thật sự cần thay đổi cách một batch được huấn luyện; có thể vẫn dùng fit(), callbacks và metrics của Keras.

**Chọn cách nào?**

| Yêu cầu | Lựa chọn thường phù hợp |
|---|---|
| MLP/CNN tuyến tính đơn giản | Sequential |
| Skip connection, nhiều input/output, tái sử dụng nhánh | Functional API |
| Điều khiển forward phức tạp, kiến trúc tùy biến mạnh | Subclassing |
| Muốn viết riêng thuật toán cập nhật nhưng giữ callbacks của fit | Subclass Model + train_step tùy biến |
| Cần can thiệp từng phép tính gradient | tf.GradientTape trong vòng huấn luyện riêng |

## 4. Từ kiến trúc đến một bài toán phân loại hoàn chỉnh

Ta xây một ví dụ **tự chứa**: phân loại vector 20 chiều thành 3 lớp. Dữ liệu tổng hợp được tạo bằng một ánh xạ tuyến tính cộng nhiễu để minh họa tổ chức chương trình, không được xem là kết quả benchmark trên dữ liệu thực.

### 4.1. Thiết lập ngẫu nhiên và chia dữ liệu

~~~python
import tensorflow as tf

keras = tf.keras
layers = keras.layers

keras.utils.set_random_seed(42)

n_examples = 2048
n_features = 20
n_classes = 3

features = tf.random.stateless_normal(
    (n_examples, n_features), seed=(11, 23)
)
teacher_weights = tf.random.stateless_normal(
    (n_features, n_classes), seed=(7, 17)
)
noise = 0.2 * tf.random.stateless_normal(
    (n_examples, n_classes), seed=(5, 19)
)
teacher_logits = tf.linalg.matmul(features, teacher_weights) + noise
labels = tf.argmax(teacher_logits, axis=1, output_type=tf.int32)

# Chia 1600 / 256 / 192 ví dụ; chỉ dùng tập cuối để kiểm tra sau cùng.
x_train, y_train = features[:1600], labels[:1600]
x_val, y_val = features[1600:1856], labels[1600:1856]
x_test, y_test = features[1856:], labels[1856:]
~~~

Đây là ví dụ tạo dữ liệu độc lập qua các mẫu rồi chia theo chỉ số. Với dữ liệu thực, **phương pháp chia phải phản ánh cách mô hình được dùng**:

- Ảnh cùng bệnh nhân, thiết bị hoặc địa điểm có thể cần gom theo nhóm khi chia để tránh rò rỉ.
- Chuỗi thời gian nên chia theo trật tự thời gian và cẩn thận với các cửa sổ chồng lấn.
- Văn bản có câu gần trùng lặp cần được kiểm soát giữa các tập.
- Dữ liệu đồ thị có thể cần tách theo nút, cạnh, thời gian hoặc cả đồ thị, tùy nhiệm vụ; việc cho thông tin qua cạnh giữa các phần chia cần được xác định rõ.
- Các phép chuẩn hóa có tham số học từ dữ liệu (mean, std, vocabulary, tokenizer được học, v.v.) phải được **fit trên train** rồi áp dụng nguyên quy tắc lên validation/test.

### 4.2. Pipeline bằng tf.data

~~~python
batch_size = 64

train_ds = (
    tf.data.Dataset.from_tensor_slices((x_train, y_train))
    .shuffle(buffer_size=1600, seed=42, reshuffle_each_iteration=True)
    .batch(batch_size)
    .prefetch(tf.data.AUTOTUNE)
)

val_ds = (
    tf.data.Dataset.from_tensor_slices((x_val, y_val))
    .batch(batch_size)
    .prefetch(tf.data.AUTOTUNE)
)

test_ds = (
    tf.data.Dataset.from_tensor_slices((x_test, y_test))
    .batch(batch_size)
    .prefetch(tf.data.AUTOTUNE)
)
~~~

**tf.data.Dataset** xây pipeline theo luồng, hữu ích khi dữ liệu lớn hoặc có tiền xử lý. Hai thao tác quan trọng:

- shuffle() xáo dữ liệu train trong một buffer. Nếu buffer nhỏ hơn tập, thứ tự chỉ được xáo tương đối trong vùng buffer; không mặc nhiên là hoán vị toàn bộ dữ liệu.
- prefetch() cho phép chuẩn bị batch tiếp theo song song với việc xử lý batch hiện tại khi hệ thống hỗ trợ.

Với pipeline đọc ảnh/âm thanh từ tệp, có thể thêm map() để decode, resize, chuẩn hóa, augment. Đặt các phép biến đổi nặng và cache có chủ đích theo dung lượng RAM/đĩa; cache **sau augmentation ngẫu nhiên** có thể vô tình cố định một lần augment cho mọi epoch. Với dữ liệu có kích thước thay đổi, xem xét padding và masking, bucket theo độ dài hoặc ragged tensor khi layer hỗ trợ.

## 5. Huấn luyện cấp cao bằng compile() và fit()

### 5.1. Định nghĩa mô hình, loss và optimizer

~~~python
def make_classifier():
    return keras.Sequential(
        [
            keras.Input(shape=(n_features,)),
            layers.Dense(64, activation="relu"),
            layers.Dropout(0.2),
            layers.Dense(n_classes),  # đầu ra logits
        ],
        name="vector_classifier",
    )


model = make_classifier()
model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=1e-3),
    loss=keras.losses.SparseCategoricalCrossentropy(from_logits=True),
    metrics=[keras.metrics.SparseCategoricalAccuracy(name="accuracy")],
)
~~~

Ở đây:

- Dense cuối không có softmax, nên loss dùng **from_logits=True**.
- Nhãn là số nguyên 0, 1, 2; SparseCategoricalCrossentropy phù hợp. Nếu nhãn là vector one-hot, dùng CategoricalCrossentropy tương ứng.
- Adam điều chỉnh cập nhật từ gradient và các trạng thái động lượng của optimizer.
- Accuracy giúp theo dõi chất lượng nhưng không thay thế loss trong bước tính gradient.

Một bảng ghép đầu ra/loss thông dụng:

| Bài toán | Đầu ra mô hình | Loss gợi ý | Lưu ý |
|---|---|---|---|
| Phân loại nhiều lớp, nhãn nguyên | K logits | SparseCategoricalCrossentropy(from_logits=True) | Nhãn từ 0 đến K-1. |
| Phân loại nhiều lớp, nhãn one-hot | K logits | CategoricalCrossentropy(from_logits=True) | Mỗi hàng nhãn có K phần tử. |
| Phân loại nhị phân | 1 logit | BinaryCrossentropy(from_logits=True) | Nhãn 0/1, cần shape tương thích. |
| Phân loại đa nhãn | K logits độc lập | BinaryCrossentropy(from_logits=True) | Mỗi lớp có nhãn 0/1 riêng. |
| Hồi quy giá trị thực | Giá trị dự đoán thực | MeanSquaredError hoặc MeanAbsoluteError | Chuẩn hóa đơn vị và xem độ nhạy với ngoại lai. |

**Không áp softmax trước rồi vẫn đặt from_logits=True.** Hai thiết lập đó mô tả hai dạng đầu ra khác nhau và phối hợp sai có thể khiến loss/gradient không đúng. Nếu chủ động áp softmax trong model, loss tương ứng phải nhận xác suất (from_logits=False); cách giữ logits thường tiện và ổn định số hơn.

### 5.2. fit, validation và callback

~~~python
callbacks = [
    keras.callbacks.EarlyStopping(
        monitor="val_loss",
        patience=5,
        restore_best_weights=True,
    ),
    keras.callbacks.ModelCheckpoint(
        filepath="best_classifier.keras",
        monitor="val_loss",
        save_best_only=True,
    ),
]

history = model.fit(
    train_ds,
    validation_data=val_ds,
    epochs=30,
    callbacks=callbacks,
    verbose=2,
)
~~~

fit() lo phần lớn các công việc thường gặp: lặp qua epoch/batch, chạy forward, tính loss, gọi autodiff để tối ưu, cập nhật metric, chạy validation và gọi callback.

- **EarlyStopping** dừng khi val_loss không cải thiện đủ lâu; restore_best_weights khôi phục **trọng số model** tốt nhất theo metric được theo dõi, không mặc nhiên khôi phục toàn bộ trạng thái optimizer của thời điểm đó.
- **ModelCheckpoint** lưu mô hình tốt nhất theo tiêu chí giám sát. Ví dụ trên tạo tệp ở thư mục làm việc của quá trình chạy khi callback được thực thi; đây là một sản phẩm của ví dụ minh họa, không phải dữ liệu đầu vào cần có sẵn.
- history.history lưu danh sách số đo như loss, accuracy, val_loss và val_accuracy theo epoch. Kết quả phụ thuộc seed, môi trường và phần cứng; không nên ghi một con số accuracy kỳ vọng nếu chưa chạy thực nghiệm.

Có thể đổi learning rate bằng callback, ví dụ ReduceLROnPlateau, nhưng phải theo dõi đồng thời lịch learning rate và điều kiện dừng để so sánh công bằng giữa các thí nghiệm.

### 5.3. Đánh giá tập test sau khi chốt cấu hình

~~~python
test_metrics = model.evaluate(test_ds, return_dict=True, verbose=0)
print(test_metrics)

# Dự đoán logits -> xác suất -> nhãn
sample_logits = model.predict(x_test[:5], verbose=0)
sample_probs = tf.nn.softmax(sample_logits, axis=-1)
sample_classes = tf.argmax(sample_probs, axis=-1)
print(sample_classes.numpy())
~~~

**Không dùng test để chọn epoch, kiến trúc, ngưỡng hoặc hyperparameter.** Dùng train để tối ưu trọng số, validation để chọn cấu hình, rồi dùng test giữ riêng để ước lượng hiệu năng cuối cùng. Nếu cùng một tập test được dùng lặp đi lặp lại để ra quyết định, nó đã trở thành một phần của quá trình chọn mô hình.

Ngoài accuracy, với lớp hiếm nên xem confusion matrix, precision/recall, F1, PR-AUC và phân phối kết quả theo nhóm. Với hồi quy, theo dõi MAE/RMSE theo đơn vị thực, có thể kèm khoảng tin cậy hoặc độ phân tán theo các lần chạy.

### 5.4. Lưu và khôi phục mô hình

~~~python
model.save("classifier_final.keras")

reloaded = keras.models.load_model("classifier_final.keras")
reloaded_metrics = reloaded.evaluate(test_ds, return_dict=True, verbose=0)
print(reloaded_metrics)
~~~

Với mô hình chỉ dùng layer Keras phổ biến, định dạng lưu mô hình gốc của Keras giúp chuyển cả kiến trúc/trọng số và cấu hình liên quan khi được hỗ trợ. Với **custom layer/model**, cần bảo đảm khả năng serialize/deserialize của lớp tùy biến; với triển khai phục vụ suy luận ở môi trường khác, phải kiểm tra định dạng export và signature phù hợp phiên bản nền tảng.

Khi tái hiện thí nghiệm, lưu cả cấu hình dữ liệu, phép chuẩn hóa/tokenizer, ánh xạ nhãn, seed, phiên bản thư viện và môi trường chạy. Chỉ lưu trọng số không đủ để giải thích cách dự đoán được tạo ra.

## 6. Khi nào cần vòng huấn luyện tùy biến bằng GradientTape?

compile()+fit() đủ cho rất nhiều bài toán. Tuy nhiên, các bài toán như GAN, reinforcement learning, multi-task với nhiều optimizer, gradient accumulation đặc biệt hoặc loss phụ thuộc nhiều bước có thể cần tự kiểm soát gradient.

### 6.1. Cơ chế GradientTape

~~~python
x = tf.constant([[1.0], [2.0], [3.0]])
w = tf.Variable([[2.0]])

with tf.GradientTape() as tape:
    y = tf.linalg.matmul(x, w)
    loss = tf.reduce_mean(tf.square(y))

gradient = tape.gradient(loss, w)
print(gradient.numpy())  # [[18.666666...]]
~~~

Vì \(L=\frac{1}{3}\sum_i(2x_i)^2=\frac{4}{3}(1+4+9)=56/3\), nên:

\[
\frac{\partial L}{\partial w}
=\frac{2w}{3}\sum_i x_i^2
=\frac{4}{3}(14)
=\frac{56}{3}\approx18{,}6667.
\]

GradientTape ghi các phép toán thích hợp trong khối with và tính đạo hàm với tape.gradient(). Một tf.Variable trainable được theo dõi tự động trong ngữ cảnh mặc định. Tensor thường nếu cần tính đạo hàm theo chính nó thì phải được tape.watch(tensor) hoặc đưa vào cơ chế theo dõi tương đương.

### 6.2. Vòng train thủ công đầy đủ

Để tránh dùng lại optimizer của mô hình đã fit, ta khởi tạo một model và optimizer khác. Đoạn này dùng **train_ds và val_ds** đã tạo trong phần 4; tất cả tensor đều thuộc cùng ví dụ dữ liệu tổng hợp.

~~~python
custom_model = make_classifier()
optimizer = keras.optimizers.Adam(learning_rate=1e-3)

# Trả loss từng ví dụ; ta sẽ tự lấy trung bình.
loss_per_example = keras.losses.SparseCategoricalCrossentropy(
    from_logits=True, reduction="none"
)

for epoch in range(5):
    train_data_loss = keras.metrics.Mean()
    train_acc = keras.metrics.SparseCategoricalAccuracy()

    for x_batch, y_batch in train_ds:
        with tf.GradientTape() as tape:
            logits = custom_model(x_batch, training=True)
            individual_losses = loss_per_example(y_batch, logits)
            data_loss = tf.reduce_mean(individual_losses)

            # Bao gồm loss từ regularizer được khai báo trên layer.
            regularization_loss = (
                tf.add_n(custom_model.losses)
                if custom_model.losses
                else tf.zeros_like(data_loss)
            )
            total_loss = data_loss + regularization_loss

        variables = custom_model.trainable_variables
        gradients = tape.gradient(total_loss, variables)
        usable_gradients = [
            (grad, var)
            for grad, var in zip(gradients, variables)
            if grad is not None
        ]
        optimizer.apply_gradients(usable_gradients)

        train_data_loss.update_state(individual_losses)
        train_acc.update_state(y_batch, logits)

    val_data_loss = keras.metrics.Mean()
    val_acc = keras.metrics.SparseCategoricalAccuracy()
    for x_batch, y_batch in val_ds:
        val_logits = custom_model(x_batch, training=False)
        val_data_loss.update_state(
            loss_per_example(y_batch, val_logits)
        )
        val_acc.update_state(y_batch, val_logits)

    tf.print(
        "epoch", epoch + 1,
        "train CE", train_data_loss.result(),
        "train acc", train_acc.result(),
        "val CE", val_data_loss.result(),
        "val acc", val_acc.result(),
    )
~~~

Trong mã:

1. Forward chạy với training=True để những lớp như Dropout có đúng hành vi train.
2. Loss cho từng ví dụ được lấy trung bình theo batch, và cộng loss regularization nếu có.
3. tape.gradient tính đạo hàm của **total_loss** theo trainable_variables.
4. optimizer.apply_gradients cập nhật các biến có gradient.
5. Metric được tạo lại ở mỗi epoch, và metric validation dùng training=False.
6. train_data_loss báo **cross-entropy dữ liệu**; total_loss tối ưu có thể gồm regularization. Nếu cần theo dõi objective chính xác, phải ghi riêng loss regularization hoặc tổng loss theo cách quy đổi trọng số mẫu phù hợp.

Mã này cố ý dễ quan sát và chạy eager. Trong thí nghiệm quy mô lớn, có thể đặt một train_step vào tf.function để giảm overhead của Python, nhưng phải chú ý tracing/retracing, thao tác Python có side effect và kích thước tensor. Không nên bật graph compilation mà không đo thời gian thực tế và xác minh kết quả số học.

### 6.3. Lưu ý về loss, gradient None và clipping

Một gradient có thể là None nếu một biến không nằm trên đường dẫn từ loss hoặc bị ngắt gradient. Đừng bỏ qua hàng loạt None mà không kiểm tra kiến trúc: trong mô hình nhiều nhánh, điều đó có thể cho thấy một nhánh đã không được học.

Có thể cắt chuẩn gradient trước khi apply_gradients:

~~~python
gradients = tape.gradient(total_loss, variables)
gradients = [
    tf.clip_by_norm(g, 1.0) if g is not None else None
    for g in gradients
]
pairs = [
    (g, v) for g, v in zip(gradients, variables) if g is not None
]
optimizer.apply_gradients(pairs)
~~~

Ví dụ trên **cắt từng gradient riêng lẻ**, khác với cắt **global norm** của toàn bộ danh sách. Để cắt global norm (thường dùng khi muốn giới hạn tổng chuẩn):

~~~python
gradients, original_norm = tf.clip_by_global_norm(
    gradients, clip_norm=1.0
)
pairs = [
    (g, v) for g, v in zip(gradients, variables) if g is not None
]
optimizer.apply_gradients(pairs)
~~~

Hai khối clipping là **hai phương án thay thế**, không chạy nối tiếp trong cùng một bước cập nhật. Nếu dùng mixed precision và loss scaling, phải đặt việc unscale/cắt đúng thứ tự theo API optimizer đang dùng.

### 6.4. Giữ fit nhưng tùy biến bước train

Một lựa chọn trung gian là kế thừa keras.Model và ghi đè **train_step(data)**. Khi đó có thể tự tính GradientTape nhưng vẫn sử dụng fit(), callback, logging và cơ chế phân phối mà Keras hỗ trợ. Cách này hợp lý nếu chỉ thay đổi cách cập nhật cho một batch.

Với train_step tùy biến cần tự đảm bảo:

- Tách đúng dữ liệu và nhãn (kèm sample_weight nếu có).
- Tính cả regularization loss và áp sample weighting đúng khi bài toán yêu cầu.
- Cập nhật các metric và trả dictionary kết quả cho fit.
- Xử lý hành vi nhiều optimizer, mixed precision hoặc distributed training theo thiết kế cụ thể.

Không nên tự ghi đè train_step chỉ để thêm một layer hoặc đổi optimizer thông thường; compile()/fit() đã có các tham số tương ứng.

## 7. Train/eval mode và đường gradient

Các mô hình có Dropout hoặc BatchNormalization có thể cho đầu ra khác nhau giữa train và validation ngay cả với cùng một đầu vào.

~~~python
train_logits = model(x_train[:8], training=True)
eval_logits = model(x_train[:8], training=False)
~~~

training=False làm các layer liên quan dùng hành vi suy luận. Tuy nhiên, tham số của layer **không tự bị đóng băng** chỉ vì đang chạy với training=False.

Trong GradientTape, nếu forward được theo dõi và trainable_variables xuất hiện trên đường dẫn của loss, ta vẫn có thể tính gradient ngay cả với training=False. Ngược lại, khóa layer.trainable=False hoặc dùng tf.stop_gradient() tác động đến đường gradient theo cách khác.

~~~python
encoder = keras.Sequential(
    [keras.Input(shape=(20,)), layers.Dense(16, activation="relu")]
)
head = keras.Sequential(
    [keras.Input(shape=(16,)), layers.Dense(3)]
)

encoder.trainable = False

with tf.GradientTape() as tape:
    embedding = encoder(x_train[:32], training=False)
    logits = head(embedding, training=True)
    loss = keras.losses.sparse_categorical_crossentropy(
        y_train[:32], logits, from_logits=True
    )
    loss = tf.reduce_mean(loss)

head_grads = tape.gradient(loss, head.trainable_variables)
print(all(g is not None for g in head_grads))
~~~

Trong tình huống này, optimizer của head chỉ cập nhật head. Nếu cần fine-tune encoder, chuyển encoder.trainable=True **trước khi compile lại** nếu đang dùng fit() với mô hình đã compile; chuẩn bị optimizer và learning rate phù hợp. Với BatchNormalization, trainable và training có những tương tác riêng trong Keras nên cần kiểm tra hành vi thống kê batch khi chuyển chế độ.

### 7.1. tf.stop_gradient để cắt nhánh

~~~python
x = tf.Variable(2.0)

with tf.GradientTape() as tape:
    a = 3.0 * x
    b = tf.stop_gradient(a)
    loss = tf.square(a) + tf.square(b)

grad = tape.gradient(loss, x)
print(float(grad))  # 36.0
~~~

Giá trị forward của hai nhánh như nhau, nhưng nhánh b không truyền đạo hàm về x. Đây là công cụ quan trọng khi học biểu diễn tự giám sát, dùng target network hoặc huấn luyện nhiều thành phần. Chỉ cắt đúng nhánh mà thuật toán yêu cầu; đặt stop_gradient quá sớm làm các layer đứng trước không học.

## 8. Thiết kế layer và model theo loại dữ liệu

Một hệ thống deep learning không nên dùng chung một loại layer cho mọi kiểu cấu trúc dữ liệu.

| Kiểu dữ liệu | Khối kiến trúc minh họa | Điểm cần chú ý khi tổ chức vòng train |
|---|---|---|
| Ảnh | Conv2D + Pooling, ResNet, Vision Transformer | Augmentation chỉ trên train; kích thước ảnh và số kênh; BatchNorm khi freeze/fine-tune. |
| Âm thanh | Conv1D trên waveform, Conv2D trên spectrogram, attention | Độ dài biến đổi, sample rate, padding/masking, phân tách theo người nói hoặc nguồn ghi âm. |
| Văn bản | Embedding, RNN, Transformer | Tokenizer/vocabulary, mask padding, nhãn theo token hay theo chuỗi, tránh rò rỉ văn bản trùng. |
| Chuỗi thời gian | Conv1D, GRU/LSTM, Transformer | Trật tự thời gian, dự báo nhiều bước, tránh dùng đặc trưng tương lai. |
| Đồ thị | Message passing, graph convolution/attention | Biểu diễn cạnh và nút, batch đồ thị có kích thước khác nhau, tách tập đúng theo nhiệm vụ. |

Ví dụ mạng CNN tối giản cho ảnh RGB 64×64, 4 lớp:

~~~python
image_model = keras.Sequential(
    [
        keras.Input(shape=(64, 64, 3)),
        layers.Rescaling(1.0 / 255.0),
        layers.Conv2D(32, 3, padding="same", activation="relu"),
        layers.MaxPooling2D(2),
        layers.Conv2D(64, 3, padding="same", activation="relu"),
        layers.GlobalAveragePooling2D(),
        layers.Dense(4),
    ]
)
~~~

**Giả định:** ảnh đầu vào là tensor float có giá trị pixel gốc từ 0 đến 255. Nếu dữ liệu đã được chuẩn hóa về [0, 1], lớp Rescaling ở đây sẽ chuẩn hóa **lần thứ hai** và làm sai thang dữ liệu.

Ví dụ mô hình phân loại văn bản khi token đã được chuyển thành id số nguyên, padding bằng 0:

~~~python
text_input = keras.Input(shape=(None,), dtype="int32")
embedded = layers.Embedding(
    input_dim=10000, output_dim=64, mask_zero=True
)(text_input)
pooled = layers.GlobalAveragePooling1D()(embedded)
text_logits = layers.Dense(3)(pooled)
text_model = keras.Model(text_input, text_logits)
~~~

Embedding(mask_zero=True) có thể tạo thông tin mask cho các layer hỗ trợ masking; trước khi đưa dữ liệu vào layer tùy biến, cần kiểm tra layer có nhận và truyền mask hay không. Nếu bài toán là dự đoán từng token, không dùng GlobalAveragePooling1D vì thao tác đó xóa trục thời gian.

Ví dụ mạng thời gian cho đầu vào gồm 48 thời điểm, mỗi thời điểm 6 đặc trưng:

~~~python
series_input = keras.Input(shape=(48, 6))
series_embedding = layers.GRU(32)(series_input)
forecast = layers.Dense(1)(series_embedding)
series_model = keras.Model(series_input, forecast)
~~~

Đầu ra một số có thể phù hợp dự báo giá trị kế tiếp với loss MSE. Với dự báo nhiều bước hoặc dự báo phân phối, kiến trúc đầu ra, hàm mất mát và cách chia dữ liệu phải thay đổi tương ứng.

**Riêng dữ liệu đồ thị:** TensorFlow/Keras cơ bản không cung cấp mặc định đầy đủ mọi lớp message passing mà một bài toán GNN cần. Có thể triển khai layer tùy biến hoặc chọn thư viện đồ thị tương thích với môi trường; phải mô tả rõ adjacency/edge index, batching và mục tiêu dự đoán (nút, cạnh hay toàn đồ thị). Không nên đưa một ma trận adjacency bất kỳ vào Dense rồi gọi đó là graph convolution.

## 9. Thiết kế thí nghiệm để so sánh kiến trúc và thuật toán tối ưu

Một pipeline chạy được chưa đủ để chứng minh kiến trúc mới tốt hơn. Khi so sánh CNN với Vision Transformer, optimizer Adam với SGD hoặc hai kiểu biểu diễn văn bản, các thí nghiệm cần kiểm soát điều kiện.

### 9.1. Các yếu tố nên giữ cố định

- Cùng phân chia train/validation/test và cùng định nghĩa nhãn.
- Cùng chính sách tiền xử lý và augmentation, trừ khi chính sách đó là biến cần nghiên cứu.
- Cùng metric và quy trình chọn checkpoint.
- Cùng đơn vị ngân sách tính toán có ý nghĩa: epoch, số bước cập nhật, số ví dụ thấy, hoặc FLOPs/thời gian (tùy câu hỏi).
- Nhiều seed khi kết luận phụ thuộc mức biến thiên ngẫu nhiên.
- Ghi rõ batch size, learning-rate schedule, optimizer, weight decay, gradient clipping và mixed precision.

Bảng sổ thực nghiệm minh họa (chưa có kết quả số):

| Run | Kiến trúc | Optimizer | Batch | Learning rate | Metric chọn model | Test metric |
|---|---|---|---:|---:|---|---|
| A | MLP 2 lớp | Adam | 64 | 0,001 | val_loss | Chỉ đo sau khi chọn |
| B | MLP 3 lớp | Adam | 64 | 0,001 | val_loss | Chỉ đo sau khi chọn |
| C | MLP 2 lớp | SGD + momentum | 64 | Cần tuning riêng | val_loss | Chỉ đo sau khi chọn |

Không nên suy ra kết luận từ bảng khi cột test còn trống. Với optimizer khác nhau, dùng một learning rate tuyệt đối giống hệt chưa chắc là so sánh công bằng; có thể cần ngân sách tìm kiếm hyperparameter tương đương.

### 9.2. Ghi log tối thiểu

~~~python
for epoch, (train_loss, val_loss) in enumerate(
    zip(history.history["loss"], history.history["val_loss"]),
    start=1,
):
    print(f"epoch={epoch}, train_loss={train_loss:.4f}, val_loss={val_loss:.4f}")
~~~

Những chỉ số thường hữu ích:

- Loss train/validation theo epoch và bước cập nhật.
- Metric chính phù hợp với nhiệm vụ: accuracy/F1/PR-AUC, word error rate, MAE/RMSE, v.v.
- Learning rate, tốc độ batch/giây và mức dùng bộ nhớ nếu đang so sánh hiệu năng.
- Khoảng dao động hoặc trung bình/độ lệch chuẩn qua các seed, kèm đúng tiêu chí chọn model.

TensorBoard có thể đọc log do callback TensorBoard tạo; cần gắn callback và kiểm tra đường dẫn log khi triển khai. Nếu mục tiêu chỉ là học cơ chế, đối tượng History và checkpoint là đủ để bắt đầu; khi hệ thống lớn hơn, nên quản lý thêm cấu hình, mã nguồn và artifact theo từng run.

### 9.3. Tái lập không tuyệt đối

keras.utils.set_random_seed() giúp đặt seed cho những nguồn ngẫu nhiên phổ biến được Keras hỗ trợ. Tuy nhiên, kết quả vẫn có thể khác giữa phần cứng, phiên bản kernel/CUDA, chế độ phân tán và các phép toán không xác định. Trong môi trường TensorFlow, có thể cần thêm cơ chế bật deterministic operations và kiểm soát pipeline để tăng khả năng tái lập, đồng thời chấp nhận chi phí hiệu năng hoặc những giới hạn tương thích.

## 10. Lỗi thường gặp và phương án chẩn đoán

### 10.1. Sai shape hoặc dtype

Một Dense(Input(shape=(20,))) chờ mỗi mẫu có 20 đặc trưng; đưa vào tensor shape (B, 12) sẽ gây lỗi. Embedding nhận id nguyên, không nhận trực tiếp chuỗi ký tự hoặc one-hot float trong ví dụ ở trên.

**Chẩn đoán:** in batch_x.shape, batch_x.dtype, batch_y.shape và model.summary(); chạy thử forward trên một batch nhỏ trước khi bắt đầu fit.

### 10.2. Nhầm logits, xác suất và nhãn one-hot

Ba dạng khác nhau:

- **Logits:** số thực bất kỳ, không cần tổng bằng 1.
- **Xác suất softmax:** không âm, tổng các lớp bằng 1.
- **One-hot labels:** vector có một phần tử bằng 1, còn lại bằng 0.

Cần đối chiếu shape và cấu hình from_logits của loss. Khi đo độ chính xác phân loại nhiều lớp, argmax logits cho cùng thứ hạng nhãn như argmax softmax; khi cần xác suất để quyết định theo ngưỡng, phải qua bước chuẩn hóa thích hợp và kiểm tra calibration.

### 10.3. Không có gradient hoặc optimizer không cập nhật

Trong custom loop, lỗi có thể do:

- Tính loss ở ngoài GradientTape hoặc không nối loss đến trainable_variables.
- Dùng tf.stop_gradient, numpy() hoặc biến đổi ngoài TensorFlow khiến đường đạo hàm bị đứt.
- Khai báo layer.trainable=False trong khi kỳ vọng tối ưu nó.
- Chọn nhầm danh sách biến cho tape.gradient() hay optimizer.apply_gradients().
- Thay đổi trainable của mô hình nhưng tiếp tục dùng compile cũ không phù hợp.

**Kiểm tra:** số biến trainable, gradient None trên từng biến và khác biệt trọng số trước/sau một bước cập nhật nhỏ. Kiểm tra với dữ liệu toy giúp tách lỗi lập trình khỏi độ khó của dữ liệu thật.

### 10.4. Tạo layer mới bên trong call

~~~python
# Ví dụ sai về ý tưởng: tạo trạng thái mới mỗi lần gọi.
class IncorrectBlock(layers.Layer):
    def call(self, inputs):
        dense = layers.Dense(8)
        return dense(inputs)
~~~

Cách này có thể gây lỗi khi chạy trong chế độ trace/graph hoặc khiến các biến không được quản lý như mong muốn. Sửa bằng cách khởi tạo self.dense = layers.Dense(8) trong __init__, rồi dùng self.dense(inputs) trong call.

### 10.5. Metric train và validation không cùng ý nghĩa

Nếu train dùng augmentation và Dropout nhưng validation không dùng, train_loss có thể lớn hơn val_loss mà không có lỗi. Nếu báo trung bình **trên batch** khi batch có kích thước khác nhau, số liệu có thể lệch so với trung bình **trên mẫu**.

Đối với token-level loss cần bỏ padding bằng mask hoặc sample_weight; khi báo cáo số đo, giải thích mẫu số (số token hợp lệ, số chuỗi, số ảnh, v.v.). Không trộn loss theo phần tử và loss theo batch mà không chuẩn hóa.

### 10.6. Rò rỉ dữ liệu và checkpoint sai

Các sai lầm có thể làm kết quả đẹp giả tạo: học tham số chuẩn hóa trên cả test, tạo cửa sổ thời gian chồng lấn xuyên tập, dùng dữ liệu từ cùng người nói/bệnh nhân ở cả train và test, hoặc chọn run dựa trên test.

Nếu checkpoint được lựa chọn theo val_loss, phải đánh giá đúng mô hình/trọng số đã chọn. Nếu muốn tiếp tục huấn luyện sau khi khôi phục, cần biết có đang khôi phục cả optimizer state hay chỉ weights.

### 10.7. Sai phạm vi của tf.function

tf.function tạo graph từ mã TensorFlow được trace. Các lệnh Python side effect bên trong (append danh sách Python, tăng biến Python, tạo đối tượng tùy ý) không có bảo đảm chạy mỗi batch như trong eager. Tránh tạo tf.Variable hoặc layer mới theo mỗi lời gọi trong hàm đã trace, và kiểm tra retracing khi đầu vào thay đổi shape.

Nên viết và đối chiếu một phiên bản eager đúng trước, rồi mới tối ưu tf.function và đo cải thiện thực sự.

## 11. Bài thực hành: tự xây pipeline có kiểm chứng

**Tình huống:** Bạn có bộ dữ liệu gồm 3.000 ảnh RGB đã resize về 64×64, nhãn 0, 1, 2, 3. Dữ liệu được chia theo đối tượng thu thập thành train 2.000 ảnh, validation 500 ảnh và test 500 ảnh. Ảnh được lưu dưới dạng pixel 0–255; bạn có thể giả định các tập không chứa bản sao trùng lặp giữa các phần chia.

**Yêu cầu:**

1. Chọn kiến trúc CNN Sequential tối thiểu gồm hai Conv2D, một GlobalAveragePooling2D và Dense 4 logits. Nêu shape của đầu vào.
2. Chọn loss, optimizer và metric cho nhãn nguyên bốn lớp.
3. Mô tả vị trí chuẩn hóa pixel và augmentation để không làm sai validation/test.
4. Viết thứ tự các thao tác cho một bước huấn luyện bằng GradientTape.
5. Chỉ rõ khi nào dùng tập validation và khi nào dùng tập test.
6. Nếu lớp hiếm chiếm 1%, giải thích vì sao accuracy có thể gây hiểu lầm và đề xuất thêm số đo.

<details>
<summary>Gợi ý tự đối chiếu và lời giải tham khảo</summary>

1. keras.Input(shape=(64, 64, 3)) → Conv2D(32, 3, activation="relu") → Conv2D(64, 3, activation="relu") → GlobalAveragePooling2D() → Dense(4). Có thể thêm pooling/normalization phù hợp tùy kích thước tensor. Output shape (B, 4).
2. SparseCategoricalCrossentropy(from_logits=True), Adam và SparseCategoricalAccuracy. Không chèn softmax trước loss khi from_logits=True.
3. Rescaling(1/255) có thể là một lớp của model hoặc một phép preprocessing nhất quán trên tất cả các tập. Augmentation ngẫu nhiên chỉ dùng khi huấn luyện; validation/test dùng phép biến đổi xác định, thống nhất.
4. Forward trong tf.GradientTape → tính loss dữ liệu và regularization nếu có → tape.gradient(loss, model.trainable_variables) → optimizer.apply_gradients(pairs) → cập nhật metrics. Đặt training=True khi train và training=False khi validation.
5. Validation dùng để điều chỉnh cấu hình và chọn checkpoint; test giữ độc lập đến khi chốt toàn bộ quy trình.
6. Nếu dự đoán mọi ảnh là lớp đa số, accuracy có thể rất cao dù recall lớp hiếm bằng 0. Xem confusion matrix, precision/recall và F1/PR-AUC của lớp hiếm; chọn ngưỡng dựa trên chi phí vận hành khi phù hợp.

</details>

## 12. Bài tự kiểm tra nhanh

**Câu 1.** Một mô hình có hai đầu vào ảnh và metadata, kèm skip connection. Dùng Sequential hay Functional API thường đơn giản hơn? Vì sao?

**Câu 2.** Mô hình xuất Dense(5) không activation, nhãn là số nguyên 0–4. Nên dùng CategoricalCrossentropy hay SparseCategoricalCrossentropy? from_logits bằng bao nhiêu?

**Câu 3.** Đang huấn luyện một classifier trên embedding từ encoder đóng băng. Nếu encoder chỉ dùng để lấy đặc trưng cố định, nên đặt trainable thế nào và gọi forward ra sao?

**Câu 4.** Khi viết GradientTape thủ công, loss giảm theo train nhưng val_loss tăng liên tiếp. Điều này chắc chắn là lỗi GradientTape hay có thể là vấn đề học tổng quát?

**Câu 5.** Một callback EarlyStopping theo val_loss và restore_best_weights=True đã chọn epoch 8 là tốt nhất, nhưng huấn luyện kết thúc epoch 13. Nên dùng trọng số ở epoch nào để báo cáo test?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Functional API, vì cho phép nhiều input và cạnh nối không tuần tự. Subclassing cũng hợp lý nếu logic forward phức tạp hơn.
2. SparseCategoricalCrossentropy(from_logits=True), vì nhãn là chỉ số lớp và output là logits chưa chuẩn hóa.
3. Đặt encoder.trainable=False, gọi encoder(..., training=False), huấn luyện head với trainable=True. Nếu chỉ lấy embedding cố định, có thể cache embedding theo cách không giữ đồ thị.
4. Không chắc chắn là lỗi code. Đó có thể là overfitting, data shift hoặc đo metric không tương đương; cần kiểm tra cách chia dữ liệu, dropout/augmentation, loss và pipeline validation.
5. Trọng số được chọn theo epoch 8 (đã khôi phục) nếu tiêu chí chọn model là val_loss. Nếu tải checkpoint, phải kiểm tra đúng tệp lưu tốt nhất. Chỉ đánh giá test sau khi cấu hình đã chốt.

</details>

## 13. Bảng tra nhanh và quy trình đề xuất

| Việc cần làm | Công cụ / lời gọi điển hình | Điều phải kiểm tra |
|---|---|---|
| Tạo layer | keras.layers.Dense, Conv2D, GRU, ... | Shape, dtype, số tham số |
| Tạo kiến trúc tuần tự | keras.Sequential | Không có rẽ nhánh phức tạp |
| Tạo kiến trúc nhiều nhánh | keras.Input + keras.Model | Tên, shape, cấu trúc đầu vào/đầu ra |
| Tạo layer riêng | Kế thừa keras.layers.Layer | Khai báo state đúng; call nhận training khi cần |
| Tạo pipeline | tf.data.Dataset | Shuffle train; batch; prefetch; mask/padding |
| Gắn loss và optimizer | model.compile | Dạng label; logits hay xác suất |
| Huấn luyện tiêu chuẩn | model.fit | Callbacks, validation, checkpoint |
| Tự quản lý gradient | tf.GradientTape | Loss có nối tới biến; gradients không bất thường |
| Đánh giá | model.evaluate | Tập test độc lập; đúng đơn vị metric |
| Dự đoán | model.predict hoặc model(..., training=False) | Tiền xử lý đầu vào, định dạng output |
| Lưu/đọc mô hình | model.save, keras.models.load_model | Custom objects, môi trường, tokenizer |
| So sánh thí nghiệm | History, TensorBoard, bảng run | Seed, dữ liệu, ngân sách, metric |

Một quy trình thực hành có thể áp dụng cho ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị gồm:

1. Xác định **đơn vị dữ liệu, nhãn, metric và cách chia tập** trước khi chọn model.
2. Kiểm tra một batch mẫu: shape, dtype, mask, giá trị min/max và nhãn.
3. Viết kiến trúc đơn giản nhất có thể biểu diễn bài toán; chạy thử một forward pass.
4. Ghép đúng loss với dạng đầu ra; thử huấn luyện trên tập rất nhỏ để kiểm tra model có thể giảm loss.
5. Dùng compile()/fit() khi đủ; chỉ chuyển sang GradientTape nếu cần điều khiển thuật toán thật sự.
6. Theo dõi train/validation, lưu checkpoint theo metric đã chọn và kiểm tra các biến trainable.
7. Đánh giá một lần trên test đã giữ riêng, ghi cấu hình và các yếu tố ngẫu nhiên, rồi lặp lại với seed khi cần kết luận về mức cải thiện.

Khả năng **tổ chức layer, model và vòng huấn luyện** quyết định độ rõ ràng của thực nghiệm: cùng một bài toán sẽ dễ kiểm chứng hơn khi cấu trúc mạng, dữ liệu, loss, optimizer và đánh giá được biểu diễn tách bạch. Đây là nền tảng để so sánh cách học biểu diễn và phương pháp tối ưu bằng kết quả định lượng trong module **AI_DEEP_LEARNING**.

